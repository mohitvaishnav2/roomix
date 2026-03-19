"""
Response Assembly — formats ToolResult data into natural language.

Principles:
  - Ground every claim in actual data (room analysis, KB facts, stored recs)
  - Be explicit when context is missing
  - Never invent product names or data not present in the knowledge base
  - Keep responses concise but actionable
"""

from .schemas import Intent, ToolResult


def format_response(
    intent: Intent,
    tool_results: list[ToolResult],
    context: dict,
) -> str:
    """Dispatch to the right formatter based on classified intent."""
    formatter = _FORMATTERS.get(intent, _format_fallback)
    try:
        return formatter(tool_results, context)
    except Exception:
        return _format_fallback(tool_results, context)


# ─── Helpers ─────────────────────────────────────────────────────────

def _tool(results: list[ToolResult], name: str) -> ToolResult | None:
    return next((r for r in results if r.tool_name == name), None)


# ─── Formatters ──────────────────────────────────────────────────────

def _format_greeting(results: list[ToolResult], ctx: dict) -> str:
    mem = _tool(results, "load_user_memory")
    greeting = "Hello! I'm your RoomIX design assistant."

    if mem and mem.success:
        d = mem.data
        if d.get("has_room_analysis"):
            greeting += " I can see your room analysis is loaded."
        if d.get("persistent_preferences"):
            greeting += " I remember your preferences from before."
        last_c = d.get("last_culture")
        last_t = d.get("last_theme")
        if last_c or last_t:
            greeting += f" Last time you explored {last_c or '?'} + {last_t or '?'}."

    greeting += (
        "\n\nI can:"
        "\n• Recommend furniture, colors, and layouts for your room"
        "\n• Explain why items were recommended"
        "\n• Compare design directions (e.g., Japanese Minimal vs Arabic Royal)"
        "\n• Remember your preferences"
        "\n\nWhat would you like help with?"
    )
    return greeting


def _format_general_advice(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "general_design_advice")
    if not r or not r.success:
        return "I'd be happy to help with interior design. Could you tell me more about what you're looking for?"

    d = r.data
    advice = d.get("advice_context", {})
    parts: list[str] = []

    # KB-retrieved knowledge (the RAG part) — prioritise this
    kb_results = advice.get("knowledge_results", [])
    for entry in kb_results[:2]:
        title = entry.get("title", "")
        content = entry.get("content", "")
        if content:
            parts.append(f"**{title}**\n{content}")

    # Room-specific grounding
    rg = advice.get("room_grounding")
    if rg:
        style = rg.get("style", "")
        lighting = rg.get("lighting", "")
        if style and style != "Unknown":
            parts.append(
                f"Based on your room's **{style}** style, I'd tailor "
                f"suggestions to complement your existing aesthetic."
            )
        if lighting and "dim" in lighting.lower():
            parts.append(
                "Your room is on the dimmer side — consider adding "
                "layered lighting (ambient + task + accent) to brighten it up."
            )

    # Culture grounding from KB
    cg = advice.get("culture_grounding")
    if cg:
        guides = cg.get("guides", [])
        if guides:
            guide = guides[0]
            parts.append(f"**{cg['name']} Design**\n{guide.get('content', '')}")
        else:
            parts.append(f"For a **{cg['name']}** direction, explore its traditional materials and motifs.")

    # Theme grounding from KB
    tg = advice.get("theme_grounding")
    if tg:
        guides = tg.get("guides", [])
        if guides:
            parts.append(f"**{tg['name']} Theme**\n{guides[0].get('content', '')}")

    # Catalog products if available (when agent also searched catalog)
    cat_tool = _tool(results, "search_furniture_catalog")
    if cat_tool and cat_tool.success:
        products = cat_tool.data.get("products", [])[:3]
        if products:
            parts.append(_format_product_list(products, header="**Matching products from our catalog:**"))

    if not parts:
        return (
            "I can help with that! For the best advice, upload a room image "
            "first and pick a culture + theme. That way I can give you "
            "specific, grounded suggestions rather than generic tips."
        )

    return "\n\n".join(parts)


def _format_explain(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "explain_recommendation")
    if not r:
        return "I don't have any recommendations to explain yet. Try generating recommendations first."
    if not r.success:
        return r.error or "I couldn't find recommendations to explain."

    d = r.data
    items = d.get("explained_items", [])
    culture = d.get("culture", "your chosen culture")
    theme = d.get("theme", "your chosen theme")
    parts: list[str] = []

    for info in items:
        cat = info.get("category", "")
        item = info.get("item", {})
        name = item.get("name", item.get("title", "this item"))

        if cat == "overall":
            cc = info.get("culture_context", {})
            tc = info.get("theme_context", {})
            mats = ", ".join(cc.get("materials", ["natural materials"])[:3])
            pats = ", ".join(cc.get("patterns", ["traditional motifs"])[:2])
            parts.append(
                f"Your recommendations follow the **{culture} + {theme}** direction.\n\n"
                f"The **{culture}** aesthetic emphasises materials like {mats} "
                f"with patterns inspired by {pats}.\n\n"
                f"The **{theme}** theme adds a _{tc.get('vibe', 'distinctive')}_ "
                f"character to the overall feel."
            )
        elif cat == "furniture":
            parts.append(f"**{name}**: {item.get('description', '')} — {item.get('reason', '')}")
        elif cat == "colors":
            parts.append(
                f"**{name}** ({item.get('hex', '')}) — recommended as "
                f"{item.get('usage', 'accent')} to anchor the {culture} palette."
            )
        elif cat == "lighting":
            ls = info.get("culture_context", {}).get("lighting_style", "balanced lighting")
            parts.append(f"**{name}**: Aligned with {culture} lighting — {ls}.")
        elif cat == "layout":
            parts.append(f"**{item.get('title', name)}**: {item.get('description', '')}")

    # Knowledge context from RAG
    kb_ctx = d.get("knowledge_context", [])
    if kb_ctx:
        snippet = kb_ctx[0]
        parts.append(f"\n**Design Insight — {snippet.get('title', '')}**\n{snippet.get('content', '')}")

    room = d.get("room_context")
    if room:
        parts.append(
            f"\n_Grounded in your room analysis: {room.get('currentStyle', 'current')} "
            f"style, {room.get('lighting', 'existing')} lighting._"
        )

    return "\n\n".join(parts) if parts else (
        "Those items were recommended based on your selected culture and theme."
    )


def _format_generate(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "generate_recommendations")
    if not r:
        return "I wasn't able to generate recommendations."
    if not r.success:
        return f"Sorry, I couldn't generate recommendations: {r.error}"

    d = r.data
    recs = d.get("recommendations", {})
    culture = d.get("culture", "")
    theme = d.get("theme", "")
    has_room = d.get("has_room_context", False)

    parts = [f"Here are your **{culture} + {theme}** recommendations:\n"]

    furn = recs.get("furniture", [])
    if furn:
        parts.append("**Furniture:**")
        parts.extend(f"• {f['name']} — {f['description']}" for f in furn)

    colors = recs.get("colors", [])
    if colors:
        parts.append("\n**Color Palette:**")
        parts.extend(f"• {c['name']} ({c['hex']}) → {c['usage']}" for c in colors)

    lighting = recs.get("lighting", [])
    if lighting:
        parts.append("\n**Lighting:**")
        parts.extend(f"• {l['name']} — {l['description']}" for l in lighting)

    layout = recs.get("layout", [])
    if layout:
        parts.append("\n**Layout Tips:**")
        parts.extend(f"• {t['title']} — {t['description']}" for t in layout)

    if not has_room:
        parts.append(
            "\n_Note: These are general recommendations. Upload a room image "
            "for suggestions personalised to your actual space._"
        )

    return "\n".join(parts)


def _format_compare(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "compare_design_options")
    if not r:
        return "I couldn't run a comparison."
    if not r.success:
        return r.error or "Please specify two designs to compare."

    d = r.data
    a = d.get("option_a", {})
    b = d.get("option_b", {})
    la = a.get("label", "Option A")
    lb = b.get("label", "Option B")

    parts = [f"**Comparison: {la} vs {lb}**\n"]

    # Materials
    ma = a.get("culture_data", {}).get("materials", [])[:3]
    mb = b.get("culture_data", {}).get("materials", [])[:3]
    parts.append("**Materials:**")
    parts.append(f"• {la}: {', '.join(ma)}")
    parts.append(f"• {lb}: {', '.join(mb)}")

    # Vibe
    va = a.get("theme_data", {}).get("vibe", "N/A")
    vb = b.get("theme_data", {}).get("vibe", "N/A")
    parts.append("\n**Theme Vibe:**")
    parts.append(f"• {la}: {va}")
    parts.append(f"• {lb}: {vb}")

    # Colors
    ca = a.get("culture_data", {}).get("colors", [])[:3]
    cb = b.get("culture_data", {}).get("colors", [])[:3]
    parts.append("\n**Color Palette:**")
    parts.append(f"• {la}: {', '.join(_color_name(c) for c in ca)}")
    parts.append(f"• {lb}: {', '.join(_color_name(c) for c in cb)}")

    # Key furniture
    fa = a.get("recommendations", {}).get("furniture", [])[:2]
    fb = b.get("recommendations", {}).get("furniture", [])[:2]
    parts.append("\n**Key Furniture:**")
    for f in fa:
        parts.append(f"• {la}: {f.get('name', '?')}")
    for f in fb:
        parts.append(f"• {lb}: {f.get('name', '?')}")

    # Lighting style
    lia = a.get("culture_data", {}).get("lighting_style", "")
    lib = b.get("culture_data", {}).get("lighting_style", "")
    parts.append("\n**Lighting:**")
    parts.append(f"• {la}: {lia}")
    parts.append(f"• {lb}: {lib}")

    if not d.get("has_room_context"):
        parts.append(
            "\n_Upload a room image for a comparison grounded in your actual space._"
        )

    return "\n".join(parts)


def _format_save_pref(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "save_user_preference")
    if not r or not r.success:
        return "I wasn't able to save that preference. Could you rephrase?"

    d = r.data
    saved = d.get("saved_preferences", {})
    persistent = d.get("persistent", False)

    parts = ["Got it! I've noted your preferences:"]
    if saved.get("budget"):
        parts.append(f"• Budget: {saved['budget']}")
    if saved.get("preferred_colors"):
        parts.append(f"• Colors: {', '.join(saved['preferred_colors'])}")
    if saved.get("preferred_culture"):
        parts.append(f"• Culture leaning: {saved['preferred_culture']}")
    if saved.get("preferred_theme"):
        parts.append(f"• Theme leaning: {saved['preferred_theme']}")
    for p in saved.get("raw_preferences", []):
        parts.append(f"• \"{p}\"")

    parts.append("\nI'll factor these into future recommendations.")
    if persistent:
        parts.append("_(Saved to your profile.)_")
    else:
        parts.append("_(Saved for this session.)_")

    return "\n".join(parts)


def _format_recall(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "load_user_memory")
    if not r or not r.success:
        return "I don't have any saved memory to recall."

    d = r.data
    parts: list[str] = []

    sc = d.get("session_culture")
    st = d.get("session_theme")
    if sc or st:
        parts.append(f"**This session:** You've been exploring {sc or '—'} + {st or '—'}.")
    if d.get("has_room_analysis"):
        parts.append("Your room analysis is loaded.")
    if d.get("has_recommendations"):
        parts.append("You have active recommendations (ask me to explain or regenerate).")

    session_prefs = d.get("session_preferences", [])
    if session_prefs:
        parts.append("\n**Preferences from this session:**")
        for pref in session_prefs[-5:]:
            parts.append(f"• \"{pref}\"")

    pp = d.get("persistent_preferences", {})
    if pp:
        parts.append("\n**Your saved preferences:**")
        for key, value in pp.items():
            if key == "stated_preferences" and isinstance(value, list):
                for p in value[-3:]:
                    parts.append(f"• \"{p}\"")
            else:
                parts.append(f"• {key}: {value}")

    history = d.get("history", [])
    if history:
        parts.append(f"\n**Recent activity:**")
        for entry in history[-3:]:
            action = entry.get("action", "unknown")
            if action == "generated_recommendations":
                parts.append(
                    f"• Generated {entry.get('culture', '?')} + "
                    f"{entry.get('theme', '?')} recommendations"
                )

    lc = d.get("last_culture")
    lt = d.get("last_theme")
    if lc or lt:
        parts.append(f"\n**Last design direction:** {lc or '?'} + {lt or '?'}")

    if not parts:
        return (
            "I don't have any saved preferences or history yet. "
            "Tell me what you like (e.g., 'I prefer neutral colors and low budget') "
            "and I'll remember it!"
        )

    return "\n".join(parts)


def _format_room_question(results: list[ToolResult], ctx: dict) -> str:
    ar = _tool(results, "get_room_analysis")
    adv = _tool(results, "general_design_advice")

    if ar and not ar.success:
        return (
            "I don't have your room analysis yet. Please upload a room image "
            "using the Upload tab, then come back and I can give you specific "
            "advice based on your actual space."
        )

    parts: list[str] = []
    if ar and ar.success:
        a = ar.data.get("analysis", {})
        parts.append("**Your Room Analysis:**")
        parts.append(f"• Style: {a.get('currentStyle', 'Unknown')}")
        parts.append(f"• Lighting: {a.get('lighting', 'Unknown')}")
        parts.append(f"• Furniture: {', '.join(a.get('furniture', []))}")
        parts.append(f"• Dimensions: {a.get('dimensions', 'Unknown')}")
        parts.append(f"• Composition: {a.get('composition', 'Unknown')}")

    if adv and adv.success:
        advice = adv.data.get("advice_context", {})
        for topic in adv.data.get("topics", []):
            if topic in advice and isinstance(advice[topic], str):
                parts.append(f"\n{advice[topic]}")

    return "\n".join(parts) if parts else "Tell me more about what you'd like to know about your room."


def _format_simplify(results: list[ToolResult], ctx: dict) -> str:
    gen = _tool(results, "generate_recommendations")
    if gen and gen.success:
        base = _format_generate(results, ctx)
        return (
            f"Here's a simplified version:\n\n{base}\n\n"
            f"_Tip: For an even more minimal set, try the 'Minimal' theme._"
        )

    exp = _tool(results, "explain_recommendation")
    if exp and exp.success:
        totals = exp.data.get("total_recommendations", {})
        counts = ", ".join(f"{v} {k}" for k, v in totals.items() if v)
        return (
            f"Your current set includes {counts}. "
            f"Tell me which category to simplify (furniture, colors, lighting, layout), "
            f"or I can regenerate with a Minimal theme."
        )

    return (
        "I'd need to see your current recommendations first. "
        "Generate recommendations, then ask me to simplify."
    )


def _format_catalog_search(results: list[ToolResult], ctx: dict) -> str:
    r = _tool(results, "search_furniture_catalog")
    if not r or not r.success:
        return "I couldn't search the catalog right now. Try rephrasing your request."

    d = r.data
    products = d.get("products", [])
    filters = d.get("filters_applied", {})
    total = d.get("total_catalog_size", 0)

    if not products:
        filter_desc = []
        if filters.get("category"):
            filter_desc.append(f"category: {filters['category']}")
        if filters.get("culture"):
            filter_desc.append(f"culture: {filters['culture']}")
        if filters.get("budget"):
            filter_desc.append(f"budget: {filters['budget']}")
        hint = f" (filters: {', '.join(filter_desc)})" if filter_desc else ""
        return (
            f"I searched our catalog of {total:,} products{hint} but didn't find "
            f"exact matches. Try a broader term or different category."
        )

    parts: list[str] = []

    # Header with search context
    query = d.get("query", "")
    count = d.get("result_count", len(products))
    parts.append(f"Found **{count}** result{'s' if count != 1 else ''} for \"{query}\":\n")

    parts.append(_format_product_list(products))

    # Knowledge context if available
    kb = _tool(results, "search_design_knowledge")
    if kb and kb.success:
        kb_results = kb.data.get("results", [])
        if kb_results:
            snippet = kb_results[0]
            parts.append(f"\n**Design Tip — {snippet.get('title', '')}**\n{snippet.get('content', '')}")

    if filters.get("culture") or filters.get("theme"):
        culture = filters.get("culture", "")
        theme = filters.get("theme", "")
        label = " + ".join(filter(None, [culture, theme]))
        parts.append(f"\n_Results are curated for your **{label}** direction._")

    return "\n\n".join(parts)


def _format_product_list(products: list[dict], header: str = "") -> str:
    """Format a list of catalog products into readable bullets."""
    lines = []
    if header:
        lines.append(header)
    for p in products:
        name = p.get("name", "Unknown Product")
        price = p.get("price_raw", "")
        cat = p.get("category", "")
        mats = ", ".join(p.get("materials", [])[:2])
        budget = p.get("budget_tier", "")
        culture_fit = ", ".join(p.get("culture_fit", [])[:2])
        desc = p.get("description", "")

        # Build compact product line
        line = f"• **{name}**"
        if price:
            line += f" — {price}"
        if cat:
            line += f" ({cat})"
        details = []
        if mats:
            details.append(f"Materials: {mats}")
        if budget:
            details.append(f"Budget: {budget}")
        if culture_fit:
            details.append(f"Fits: {culture_fit}")
        if details:
            line += f"\n  {' · '.join(details)}"
        if desc and len(desc) < 120:
            line += f"\n  _{desc}_"
        lines.append(line)
    return "\n".join(lines)


def _format_fallback(results: list[ToolResult], ctx: dict) -> str:
    # Check if any tool returned useful data we can still surface
    kb = _tool(results, "search_design_knowledge")
    if kb and kb.success and kb.data.get("results"):
        snippet = kb.data["results"][0]
        return (
            f"**{snippet.get('title', 'Design Tip')}**\n{snippet.get('content', '')}\n\n"
            "Want me to dig deeper? Try asking about a specific room, culture, "
            "or search our furniture catalog."
        )

    return (
        "I'm here to help with interior design! I can:\n"
        "• Recommend furniture, colors, and layouts for your room\n"
        "• Explain why items were recommended\n"
        "• Compare design directions (e.g., Japanese Minimal vs Arabic Royal)\n"
        "• Search our furniture catalog for specific pieces\n"
        "• Remember your preferences\n\n"
        "Try: \"Give me a Scandinavian Minimal design\", "
        "\"Find me a wooden dining table\", or "
        "\"Why did you suggest that sofa?\""
    )


def _color_name(color_entry) -> str:
    """Extract color name from CULTURE_KB color tuple (hex, name)."""
    if isinstance(color_entry, (list, tuple)) and len(color_entry) >= 2:
        return str(color_entry[1])
    return str(color_entry)


def _format_generate_scene(results: list[ToolResult], ctx: dict) -> str:
    """Format the response for a scene-generation request."""
    sr = _tool(results, "generate_room_scene")

    if not sr or not sr.success:
        err = sr.error if sr else "Unknown error"
        return f"I couldn't generate the room scene. {err}"

    data = sr.data
    scene_id = data.get("scene_id", "")
    room_type = data.get("room_type", "room")
    style = data.get("style", "")
    count = data.get("object_count", 0)
    scene = data.get("scene", {})
    objects = scene.get("objects", [])

    object_list = ", ".join(o.get("label", o.get("category", "item")) for o in objects[:6])

    parts = [
        f"I've created a **{style} {room_type}** scene for you!",
        f"",
        f"**Furniture placed** ({count} items): {object_list}.",
    ]

    if scene.get("walls"):
        wall_color = scene["walls"][0].get("color_hex", "")
        if wall_color:
            parts.append(f"**Walls**: {wall_color}")

    if scene.get("floor"):
        floor_mat = scene["floor"].get("material", "wood")
        parts.append(f"**Floor**: {floor_mat}")

    parts.append("")
    parts.append(f"Open the **VR Preview** to see and interact with your room. You can drag furniture to reposition, rotate, and adjust the scene.")
    parts.append(f"")
    parts.append(f"[scene_id:{scene_id}]")

    return "\n".join(parts)


# ─── Formatter Registry ──────────────────────────────────────────────

_FORMATTERS = {
    Intent.GREETING: _format_greeting,
    Intent.GENERAL_ADVICE: _format_general_advice,
    Intent.EXPLAIN_RECOMMENDATION: _format_explain,
    Intent.GENERATE_RECOMMENDATIONS: _format_generate,
    Intent.GENERATE_SCENE: _format_generate_scene,
    Intent.COMPARE_DESIGNS: _format_compare,
    Intent.SAVE_PREFERENCE: _format_save_pref,
    Intent.RECALL_MEMORY: _format_recall,
    Intent.ROOM_CONTEXT_QUESTION: _format_room_question,
    Intent.SIMPLIFY_RECOMMENDATION: _format_simplify,
    Intent.CATALOG_SEARCH: _format_catalog_search,
    Intent.UNKNOWN: _format_fallback,
}
