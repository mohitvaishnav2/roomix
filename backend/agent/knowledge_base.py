"""
RoomIX Design Knowledge Base — structured retrieval for interior design knowledge.

This is a real knowledge base, not a chatbot template. It provides:
  - Culture-specific design guides (grounded in CULTURE_KB + extended prose)
  - Theme-specific design guides (grounded in THEME_KB + extended prose)
  - Topic-specific design knowledge (color theory, lighting, layout, materials, etc.)
  - Room-type-specific guidance
  - Small-room optimization strategies
  - Aesthetic comparison data

Retrieval is TF-IDF based over structured knowledge documents.
Each document has metadata for precise filtering/boosting.
"""

import logging
import math
import re
from collections import Counter
from typing import Any

logger = logging.getLogger("roomix.agent.knowledge_base")


# ─── Knowledge Document ─────────────────────────────────────────────

class KnowledgeDocument:
    """A single knowledge document with content and metadata for retrieval."""
    __slots__ = ("doc_id", "title", "content", "category", "tags", "metadata")

    def __init__(
        self,
        doc_id: str,
        title: str,
        content: str,
        category: str,
        tags: list[str],
        metadata: dict[str, Any] | None = None,
    ):
        self.doc_id = doc_id
        self.title = title
        self.content = content
        self.category = category
        self.tags = [t.lower() for t in tags]
        self.metadata = metadata or {}

    def full_text(self) -> str:
        return f"{self.title} {self.content}"


# ─── TF-IDF Retriever ───────────────────────────────────────────────

_STOP_WORDS = frozenset(
    "a an the is are was were be been being have has had do does did "
    "will would shall should can could may might must and or but if for "
    "in on at to from by with of this that it its them they their "
    "i me my we our you your he she".split()
)


def _tokenize(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return [w for w in words if w not in _STOP_WORDS and len(w) > 1]


class TFIDFRetriever:
    """Simple but effective TF-IDF retriever over KnowledgeDocuments."""

    def __init__(self):
        self._docs: list[KnowledgeDocument] = []
        self._doc_tokens: list[list[str]] = []
        self._idf: dict[str, float] = {}
        self._built = False

    def add_documents(self, docs: list[KnowledgeDocument]):
        self._docs.extend(docs)
        self._built = False

    def build_index(self):
        self._doc_tokens = [_tokenize(d.full_text()) for d in self._docs]
        n = len(self._docs)
        if n == 0:
            self._built = True
            return

        # Document frequency
        df: Counter = Counter()
        for tokens in self._doc_tokens:
            for w in set(tokens):
                df[w] += 1

        self._idf = {w: math.log((n + 1) / (freq + 1)) + 1 for w, freq in df.items()}
        self._built = True
        logger.info("Knowledge base index built: %d documents, %d terms", n, len(self._idf))

    def search(
        self,
        query: str,
        top_k: int = 5,
        category_filter: str | None = None,
        tag_filter: list[str] | None = None,
        boost_tags: list[str] | None = None,
    ) -> list[tuple[KnowledgeDocument, float]]:
        """Search the knowledge base. Returns (doc, score) pairs sorted by relevance."""
        if not self._built:
            self.build_index()

        query_tokens = _tokenize(query)
        if not query_tokens:
            return []

        # Query TF
        query_tf = Counter(query_tokens)
        query_vec = {w: tf * self._idf.get(w, 1.0) for w, tf in query_tf.items()}
        query_norm = math.sqrt(sum(v * v for v in query_vec.values())) or 1.0

        results: list[tuple[KnowledgeDocument, float]] = []
        tag_filter_set = {t.lower() for t in (tag_filter or [])}
        boost_set = {t.lower() for t in (boost_tags or [])}

        for i, doc in enumerate(self._docs):
            # Category filter
            if category_filter and doc.category != category_filter:
                continue
            # Tag filter (any match)
            if tag_filter_set and not tag_filter_set.intersection(doc.tags):
                continue

            tokens = self._doc_tokens[i]
            doc_tf = Counter(tokens)
            doc_vec = {w: tf * self._idf.get(w, 1.0) for w, tf in doc_tf.items()}
            doc_norm = math.sqrt(sum(v * v for v in doc_vec.values())) or 1.0

            # Cosine similarity
            dot = sum(query_vec.get(w, 0) * doc_vec.get(w, 0) for w in query_vec)
            score = dot / (query_norm * doc_norm)

            # Tag boost: boost docs whose tags match query context
            if boost_set:
                overlap = len(boost_set.intersection(doc.tags))
                score *= (1.0 + 0.3 * overlap)

            if score > 0.01:
                results.append((doc, score))

        results.sort(key=lambda x: x[1], reverse=True)
        return results[:top_k]

    @property
    def document_count(self) -> int:
        return len(self._docs)


# ─── Knowledge Base Content ──────────────────────────────────────────
# This is the real design knowledge, structured for retrieval.
# Each entry is a self-contained knowledge article.

def _build_culture_docs() -> list[KnowledgeDocument]:
    """Build knowledge documents from culture design guides."""
    docs = []

    culture_guides = {
        "Indian Traditional": {
            "overview": (
                "Indian Traditional interior design draws on centuries of craftsmanship. "
                "The palette centres on warm golds, deep maroons, ivory, and sandalwood tones. "
                "Key materials include teak, rosewood, brass, marble, and silk. "
                "Patterns feature paisley, mandala motifs, jali lattice screens, and block printing. "
                "Furniture tends toward low carved seating (diwan), ornate jharokha shelves, "
                "brass temple bells as accents, and embroidered floor cushions. "
                "Lighting uses warm layers: brass lanterns, diyas, and candles create an inviting ambience."
            ),
            "materials_deep": (
                "Teak is the foundation timber — resistant, warm-toned, and carveable. "
                "Rosewood adds darker contrast for statement pieces. Brass appears everywhere: "
                "door handles, lanterns, urlis (decorative bowls), and furniture inlay. "
                "Marble flooring or tabletops bring coolness and formality. "
                "Silk and hand-woven cotton provide textile layers — look for Banarasi, Ikat, or Kalamkari prints."
            ),
            "layout": (
                "Indian Traditional layouts emphasise a central gathering area. "
                "The diwan or floor seating arrangement is often against the longest wall. "
                "A pooja corner or decorative niche serves as a spiritual focal point. "
                "Rooms tend toward warm density — negative space is filled with textiles, "
                "cushions, and decorative objects. Symmetry is valued but not rigid."
            ),
            "lighting": (
                "Layered warm lighting is essential. Primary fixtures can be brass chandeliers "
                "or hanging lanterns with coloured glass. Task lighting uses articulated brass lamps. "
                "Accent lighting through diyas and candle holders placed at varying heights "
                "creates the characteristic warm glow. LED strips in warm white (2700K) "
                "work well behind carved screens for modern interpretation."
            ),
            "small_room": (
                "In small spaces, use wall-mounted jharokha shelves instead of floor cabinets. "
                "Choose a single carved furniture piece as the focal point. "
                "Use mirrors with ornate frames to expand visual space. "
                "Limit textile layers to prevent overwhelming — one statement rug, "
                "two to three cushions, and sheer curtains in gold or ivory."
            ),
        },
        "Japanese": {
            "overview": (
                "Japanese interior design follows principles of wabi-sabi — finding beauty "
                "in imperfection and transience. The palette is muted: charcoal, rice paper white, "
                "matcha green, warm wood tones. Materials include bamboo, hinoki cypress, "
                "rice paper (washi), natural stone, and linen. Furniture is low-profile: "
                "tatami platform beds, shoji sliding dividers, minimalist tansu chests, "
                "and zaisu floor chairs. Lighting is soft and diffuse — paper lanterns "
                "and indirect LEDs avoid harsh shadows."
            ),
            "materials_deep": (
                "Hinoki cypress is prized for its scent and antibacterial properties — ideal for "
                "bathing areas and structural elements. Bamboo serves for screens, flooring accents, "
                "and decorative pieces. Washi (rice paper) filters light beautifully in shoji "
                "screens and lanterns. Tatami mats define floor zones and add soft texture. "
                "Stone appears as decorative elements — river stones in entryways or "
                "small zen garden installations."
            ),
            "layout": (
                "Japanese layouts prioritise negative space (ma). Each object earns its place. "
                "Traffic flow is fluid — sliding shoji screens allow rooms to transform. "
                "The tokonoma alcove is the traditional focal point: a single scroll, "
                "flower arrangement, or sculptural object. Furniture sits low, maintaining "
                "an uninterrupted sightline across the room. Storage is hidden — tansu chests "
                "and built-in closets keep surfaces clear."
            ),
            "lighting": (
                "Soft, diffuse lighting is essential. Paper lanterns (akari) cast warm, "
                "shadowless light. Indirect LEDs behind screens or along ceiling coves provide "
                "ambient illumination without visible fixtures. Natural light is maximised "
                "through shoji screens that filter while maintaining brightness. "
                "Avoid pendant clusters or spotlights — the goal is even, gentle illumination."
            ),
            "small_room": (
                "Japanese design excels in small spaces. Use sliding shoji screens instead of "
                "hinged doors to save floor area. The tatami platform bed with under-storage "
                "eliminates the need for a separate dresser. A single tokonoma alcove provides "
                "focal interest without clutter. Keep colour monotone — warm white walls with "
                "a single charcoal accent wall. Floor-level seating (zabuton cushions) keeps "
                "the visual ceiling high."
            ),
        },
        "Arabic": {
            "overview": (
                "Arabic interior design celebrates geometric precision and ornamental richness. "
                "The palette features desert gold, royal blue, sand, and henna. "
                "Materials include zellige tile, carved plaster, copper, walnut, and velvet. "
                "Patterns are geometric: arabesque, star-and-cross, muqarnas (honeycomb vaulting). "
                "Furniture includes arched alcove bookshelves, hammered copper tray tables, "
                "majlis floor sofas, and mosaic side tables. Lighting uses pierced metalwork "
                "lanterns that cast intricate shadow patterns."
            ),
            "materials_deep": (
                "Zellige tiles are hand-cut terracotta glazed in vivid colours — each piece "
                "unique, creating subtle variation across surfaces. Carved plaster (stucco) "
                "adds depth to walls and archways. Copper appears hammered into tabletops, "
                "lanterns, and decorative bowls. Walnut provides warmth for structural furniture. "
                "Velvet and heavy cotton in jewel tones dress seating and window treatments."
            ),
            "layout": (
                "The majlis (gathering space) is central — a U-shaped or L-shaped low seating "
                "arrangement along walls with a central tray table. Arched doorways and "
                "alcoves create rhythm. A central courtyard or water feature (even a small "
                "tabletop fountain) anchors the space. Symmetry is important — balanced "
                "arrangements of lanterns, cushions, and decorative objects."
            ),
            "lighting": (
                "Pierced metalwork lanterns are the signature — they cast geometric shadow patterns "
                "across walls and ceilings, especially at night. Coloured glass insets in "
                "lanterns add jewel-toned light. Wall sconces with brass finish provide task "
                "lighting. Candles in glass holders add warmth. Avoid overhead fluorescent — "
                "the goal is warm, atmospheric, layered light."
            ),
            "small_room": (
                "In small spaces, use one feature wall with zellige tile or a geometric stencil. "
                "Wall-mounted lanterns save floor space. A single copper tray table serves as "
                "the centrepiece. Floor cushions replace bulky chairs. "
                "Use mirrors with arched frames to amplify light. "
                "Limit the palette to sand + one accent colour (royal blue or henna)."
            ),
        },
        "Mediterranean": {
            "overview": (
                "Mediterranean design embodies relaxed coastal warmth. The palette features "
                "Aegean blue, white, terracotta, and olive. Materials include terracotta, "
                "wrought iron, natural stone, whitewashed plaster, and olive wood. "
                "Patterns are rustic: hand-painted tiles, mosaic borders, textured plaster. "
                "Furniture is sturdy and organic: wrought-iron daybed, terracotta urns, "
                "farmhouse dining tables, stone-top consoles. Lighting leverages bright "
                "natural light with wrought-iron pendant fixtures."
            ),
            "materials_deep": (
                "Terracotta — both as tile flooring and as decorative planters — defines "
                "the base layer. Wrought iron appears in railings, light fixtures, and "
                "furniture frames. Natural stone (travertine, limestone) provides cool surfaces. "
                "Whitewashed plaster on walls creates the characteristic sun-bleached feel. "
                "Olive wood brings warmth to cutting boards, bowls, and accent furniture."
            ),
            "layout": (
                "Mediterranean layouts blur indoor-outdoor boundaries. Large windows, "
                "French doors, and covered terraces extend living space. Furniture groupings "
                "are informal — a farmhouse table for gathering, a daybed for lounging. "
                "A courtyard or balcony is treated as an additional room. "
                "Archways between rooms maintain openness while defining zones."
            ),
            "lighting": (
                "Natural light is maximised — large windows without heavy drapes. "
                "Sheer white curtains filter harsh midday sun. Wrought-iron pendant lights "
                "with warm bulbs for evenings. Candle lanterns on tables and ledges. "
                "Outdoor string lights for covered terraces. "
                "Avoid cool-toned LEDs — the feel should be golden and warm."
            ),
            "small_room": (
                "White walls are your best tool — they reflect light and create airiness. "
                "A single terracotta accent wall or tile backsplash provides character "
                "without closing the space. Use wrought-iron wall hooks instead of standing "
                "furniture. A small olive wood console replaces a full sideboard. "
                "One large mirror in a stone or iron frame doubles visual depth."
            ),
        },
        "Scandinavian": {
            "overview": (
                "Scandinavian design prioritises function, light, and understated warmth. "
                "The palette features warm white, sage, Nordic blue, and pale wood. "
                "Materials include light oak, birch plywood, wool, linen, and concrete. "
                "Patterns are geometric and minimal: clean lines and hygge textures. "
                "Furniture is elegant-functional: curved linen sofas, oak dining tables "
                "with tapered legs, modular shelving, sheepskin accent chairs. "
                "Lighting maximises natural light with pendant clusters and floor lamps."
            ),
            "materials_deep": (
                "Light oak and birch are the primary timbers — their pale tone keeps "
                "rooms bright even in low light. Plywood in birch or ash is used for "
                "shelving and characteristic bent pieces. Wool and linen add textile "
                "warmth without visual weight. Concrete appears as accent — a table base, "
                "planter, or statement wall. Ceramics in matte glazes provide subtle decoration."
            ),
            "layout": (
                "Functionality drives layout. Every piece serves a purpose. "
                "Open-plan living connects kitchen, dining, and lounge. "
                "A reading nook with a floor lamp is characteristic. "
                "Storage is built-in and hidden. Rugs define zones within open space. "
                "Negative space is valued — rooms feel uncluttered but not sparse."
            ),
            "lighting": (
                "Natural light is sacred in Scandi design — leave windows unobstructed. "
                "Pendant clusters (3-5 small pendants at varied heights) over dining tables. "
                "Floor lamps beside reading chairs. Candles everywhere — the hygge factor. "
                "Warm white (2700K) throughout. Task lighting as needed but never harsh."
            ),
            "small_room": (
                "Scandinavian design is inherently space-efficient. Light colours open up "
                "any room. Multi-functional furniture: storage benches, fold-down desks, "
                "nesting tables. A single statement pendant replaces heavy light fixtures. "
                "Mirror tiles or leaning mirrors expand space. "
                "One warm textile (sheepskin throw, wool rug) prevents clinical feel."
            ),
        },
        "African": {
            "overview": (
                "African interior design draws on bold pattern, earthy materials, and "
                "handcrafted character. The palette features earth brown, Sahara gold, "
                "forest green, and laterite red. Materials include mud cloth, woven sisal, "
                "ebony, copper, and kente fabric. Patterns are geometric and bold: "
                "kuba cloth, adinkra symbols, tribal stripes. Furniture is handcrafted: "
                "carved stools, rattan pendant chairs, mud-cloth sofas, bone-inlay tables. "
                "Lighting uses warm, earthy fixtures: woven basket pendants and candlelight."
            ),
            "materials_deep": (
                "Mud cloth (bògòlanfini) — traditionally dyed cotton from Mali — provides "
                "the most recognisable textile. Sisal and jute appear as rugs, baskets, "
                "and wall hangings. Ebony and teak provide dark, dramatic furniture timber. "
                "Copper is forged into decorative bowls, lamp bases, and tabletop accents. "
                "Kente cloth (woven silk/cotton) adds colour in cushions and table runners."
            ),
            "layout": (
                "African layouts centre on a gathering space — a large communal seating "
                "area with mixed seating heights (floor cushions, carved stools, low sofas). "
                "A crafted centrepiece (carved mask, large basket, or sculptural object) "
                "anchors the room. Wall displays of woven baskets or masks create visual texture. "
                "The layout is informal and inviting — designed for conversation."
            ),
            "lighting": (
                "Woven basket pendant lights are signature — they cast warm, patterned shadows. "
                "Copper lamp bases with warm bulbs add task lighting. Candlelight and "
                "lanterns for accent. Natural light welcomed through open windows. "
                "Avoid chrome or stainless finishes — warm metals (copper, brass) complement "
                "the overall warmth."
            ),
            "small_room": (
                "Use one feature wall with a basket gallery (flat woven baskets arranged "
                "organically). Choose one major textile moment — a mud cloth sofa cover "
                "or a kente cushion set. A single carved stool serves as both seating "
                "and sculpture. Sisal rug grounds the space with texture without pattern "
                "overload. Warm wall colour (terracotta or golden) keeps the space intimate."
            ),
        },
        "Western Modern": {
            "overview": (
                "Western Modern design emphasises clean lines, polished materials, and "
                "curated asymmetry. The palette features charcoal, white, accent blue, "
                "and warm beige. Materials include steel, glass, engineered veneer, "
                "leather, and polished concrete. Patterns use colour blocking, asymmetric "
                "composition, and textured neutrals. Furniture is sleek: L-shaped sectionals, "
                "glass-steel coffee tables, floating media consoles, leather lounge chairs. "
                "Lighting is layered: recessed LEDs with statement pendants."
            ),
            "materials_deep": (
                "Steel and glass provide the structural vocabulary — clean edges, "
                "reflective surfaces, industrial strength. Engineered veneer in walnut "
                "or oak adds warmth to floating shelves and console surfaces. "
                "Leather in black, cognac, or caramel provides the key upholstery texture. "
                "Polished concrete for floors or accent walls brings raw modernity. "
                "Terrazzo is making a comeback as a countertop and tabletop material."
            ),
            "layout": (
                "Open-plan is default. Kitchen-living-dining flows without walls. "
                "A large area rug defines the lounge zone. The media wall or fireplace "
                "serves as the focal point. Furniture floats away from walls. "
                "Asymmetric balance — a large sofa balanced by two smaller chairs "
                "rather than a matching pair. Art and sculpture placed with intention."
            ),
            "lighting": (
                "Recessed LEDs (4000K cool white) provide ambient light without visible "
                "fixtures. Statement pendants or arc floor lamps serve as sculptural "
                "elements AND light sources. Under-cabinet LEDs in kitchens. "
                "Accent lighting on art pieces. Smart dimmable systems for mood control. "
                "Avoid warm yellow — clean white keeps the modern aesthetic."
            ),
            "small_room": (
                "Glass and mirrors are your allies in small modern spaces. "
                "A glass coffee table maintains sightlines. Floating shelves keep "
                "floor space clear. One accent wall in charcoal or textured veneer "
                "creates depth without clutter. Wall-mounted media console eliminates "
                "the need for a TV stand. Low-profile furniture maintains headroom."
            ),
        },
    }

    for culture, guides in culture_guides.items():
        culture_lower = culture.lower().replace(" ", "_")
        for aspect, content in guides.items():
            docs.append(KnowledgeDocument(
                doc_id=f"culture_{culture_lower}_{aspect}",
                title=f"{culture} — {aspect.replace('_', ' ').title()}",
                content=content,
                category="culture",
                tags=[culture_lower, aspect, "culture", "design guide"],
                metadata={"culture": culture, "aspect": aspect},
            ))

    return docs


def _build_theme_docs() -> list[KnowledgeDocument]:
    """Build knowledge documents for theme guides."""
    docs = []

    theme_guides = {
        "Minimal": {
            "overview": (
                "Minimal design is about intentional reduction. Every object must earn "
                "its place. The palette is monochromatic — whites, greys, blacks with "
                "one or two warm neutrals. Materials are high-quality and tactile: "
                "matte concrete, natural linen, brushed steel, light wood. "
                "Negative space is the primary design tool — the space between objects "
                "matters as much as the objects themselves. Furniture has clean silhouettes "
                "with hidden hardware. Storage is concealed. Surfaces are clear."
            ),
            "colour_strategy": (
                "Base: warm white (not stark) or soft grey. Accent: one natural tone — "
                "pale wood, charcoal, or warm beige. Material texture replaces colour variety. "
                "Avoid more than 3 colours including neutrals. The 60-30-10 rule skews "
                "toward 70-20-10 in minimal design. Matte finishes only."
            ),
            "furniture_approach": (
                "Choose fewer, better pieces. One sofa, not a sofa set. One statement "
                "chair, not four. Every piece should have clean lines and minimal hardware. "
                "Hidden-handle storage is essential. Multi-functional pieces (storage ottoman, "
                "bed with drawers) reduce item count. Platform beds without headboards. "
                "Floating shelves instead of bookcases."
            ),
        },
        "Classic": {
            "overview": (
                "Classic design values symmetry, balance, and timeless quality. "
                "Materials are natural: solid wood, linen, stone, brass. Colour palettes "
                "are neutral-warm: cream, taupe, soft sage, dusty blue. "
                "Furniture is well-proportioned with traditional silhouettes — wingback chairs, "
                "pedestal tables, statement mirrors. Quality craftsmanship over trend. "
                "Rooms feel collected over time, not assembled at once."
            ),
            "colour_strategy": (
                "Neutral-warm base with muted accent colours. Cream or warm white walls. "
                "Upholstery in taupe, oatmeal, or soft grey. Accent colours (dusty blue, "
                "sage, muted burgundy) appear in cushions, art, and small decor. "
                "Metallics in brass or antique gold. Avoid trendy neon or saturated tones."
            ),
            "furniture_approach": (
                "Investment pieces with traditional proportions. A real wood dining table "
                "that seats 6-8. Upholstered chairs with rolled arms. Pedestal side tables. "
                "A statement mirror above a console. Built-in bookshelves. "
                "Mix periods subtly — a mid-century lamp on a traditional desk works."
            ),
        },
        "Royal": {
            "overview": (
                "Royal design is unapologetically opulent. Deep jewel tones — emerald, "
                "sapphire, ruby, gold — dominate. Materials are luxurious: velvet, "
                "marble, gold leaf, crystal, dark hardwood. Furniture is statement: "
                "tufted Chesterfield sofas, marble-top tables, gilded mirrors, "
                "crystal chandeliers. Pattern is rich: damask, brocade, ornate scrollwork. "
                "Every surface has detail. Minimalism has no place here."
            ),
            "colour_strategy": (
                "Deep base colours: navy, emerald, burgundy, or black. Metallic accents "
                "in gold, brass, or bronze on every surface. White marble provides contrast. "
                "Velvet in jewel tones for upholstery. Wallpaper with damask or medallion "
                "patterns. The effect should be rich and layered, never flat."
            ),
            "furniture_approach": (
                "Oversized, statement pieces. A tufted Chesterfield sofa in velvet. "
                "A marble dining table with ornate legs. Gilded picture frames floor-to-ceiling. "
                "A crystal chandelier as the room's crown. Ornate carved headboards. "
                "Console tables with marble tops and gold bases. Ottomans with nailhead trim."
            ),
        },
        "Gen Z": {
            "overview": (
                "Gen Z design is expressive, sustainable, and eclectic. It mixes thrifted "
                "vintage with modern pieces, prioritises eco-friendly materials, and "
                "embraces personal expression. The palette is warm and vibrant — dusty pink, "
                "warm terracotta, sage green, lavender, with unexpected neon accents. "
                "DIY elements, gallery walls, and collected objects tell a personal story. "
                "The vibe is cosy, authentic, and Instagram-ready."
            ),
            "colour_strategy": (
                "Warm pastels as base: dusty pink, warm terracotta, sage green. "
                "Pop accents in unexpected places — a neon sign, a bright yellow chair, "
                "a gradient ombre wall. Colour blocking on accent walls. "
                "Mix warm and cool tones fearlessly. No matchy-matchy — cohesion comes "
                "from overall warmth, not colour repetition."
            ),
            "furniture_approach": (
                "Mix and match is the rule. A vintage dresser next to a modern desk. "
                "Thrifted art in new frames. Modular furniture that can be rearranged. "
                "Floor cushions and poufs for flexible seating. A statement piece found "
                "at a flea market. Sustainable materials: bamboo, recycled plastic, "
                "reclaimed wood. IKEA hacks and DIY projects welcome."
            ),
        },
    }

    for theme, guides in theme_guides.items():
        theme_lower = theme.lower().replace(" ", "_")
        for aspect, content in guides.items():
            docs.append(KnowledgeDocument(
                doc_id=f"theme_{theme_lower}_{aspect}",
                title=f"{theme} Theme — {aspect.replace('_', ' ').title()}",
                content=content,
                category="theme",
                tags=[theme_lower, aspect, "theme", "design guide"],
                metadata={"theme": theme, "aspect": aspect},
            ))

    return docs


def _build_topic_docs() -> list[KnowledgeDocument]:
    """Build knowledge documents for cross-cutting design topics."""
    topic_docs = [
        # Color Theory
        KnowledgeDocument(
            doc_id="topic_color_60_30_10",
            title="The 60-30-10 Colour Rule",
            content=(
                "The 60-30-10 rule is the most reliable colour distribution formula. "
                "60% dominant colour (typically walls and large surfaces), 30% secondary "
                "(upholstery, curtains, rugs), 10% accent (throw pillows, art, vases). "
                "This creates visual hierarchy and prevents either monotony or chaos. "
                "In practice: paint walls your dominant, choose furniture in your secondary, "
                "and scatter your accent through small items you can easily change."
            ),
            category="topic", tags=["color", "colour", "palette", "rule", "proportion"],
        ),
        KnowledgeDocument(
            doc_id="topic_color_warm_cool",
            title="Warm vs Cool Colour Psychology",
            content=(
                "Warm colours (reds, oranges, yellows, warm neutrals) advance — they make "
                "spaces feel intimate and cosy. Best for living rooms, dining spaces, bedrooms "
                "you want to feel enveloping. Cool colours (blues, greens, purples, cool greys) "
                "recede — they make spaces feel larger and calmer. Best for bathrooms, "
                "home offices, bedrooms you want to feel restful. "
                "Mixing both is powerful: warm base + cool accent creates sophisticated spaces."
            ),
            category="topic", tags=["color", "colour", "warm", "cool", "psychology"],
        ),
        KnowledgeDocument(
            doc_id="topic_color_contrast",
            title="Using Contrast Effectively",
            content=(
                "Contrast drives visual interest. A dark sofa against light walls creates "
                "instant depth. A light sculpture on a dark shelf draws the eye. "
                "Three types of contrast: value (light/dark), hue (complementary colours), "
                "and saturation (muted/vivid). Most successful rooms use value contrast "
                "as the primary driver. Avoid equal contrast everywhere — have a clear "
                "hierarchy of where the eye should land."
            ),
            category="topic", tags=["color", "colour", "contrast", "depth"],
        ),

        # Lighting
        KnowledgeDocument(
            doc_id="topic_lighting_layers",
            title="The Three Layers of Lighting",
            content=(
                "Every well-lit room needs three layers: ambient (overall illumination — "
                "ceiling fixtures, recessed lights), task (directional light for specific "
                "activities — desk lamps, reading lights, under-cabinet LEDs), and accent "
                "(decorative and highlighting — wall sconces, picture lights, LED strips). "
                "Dimmer switches on ambient lighting are non-negotiable — they let you "
                "shift from functional to atmospheric in seconds."
            ),
            category="topic", tags=["lighting", "ambient", "task", "accent", "layers"],
        ),
        KnowledgeDocument(
            doc_id="topic_lighting_kelvin",
            title="Colour Temperature Guide (Kelvin)",
            content=(
                "2700K (warm white): living rooms, bedrooms, dining — cosy, golden warmth. "
                "3000K (soft white): transitional spaces, hallways — slightly brighter but still warm. "
                "3500K (neutral): kitchens, bathrooms — balanced, no colour cast. "
                "4000K (cool white): home offices, garages — energising, clear light. "
                "5000K+ (daylight): workshops, studios — maximum clarity but can feel clinical. "
                "Never mix Kelvin temperatures in the same room — pick one temperature and stay consistent."
            ),
            category="topic", tags=["lighting", "kelvin", "temperature", "warm", "cool", "bulb"],
        ),
        KnowledgeDocument(
            doc_id="topic_lighting_natural",
            title="Maximising Natural Light",
            content=(
                "Natural light makes any room feel larger and more alive. "
                "Use sheer curtains instead of heavy drapes to maintain privacy without "
                "blocking light. Place mirrors opposite windows to bounce light deeper "
                "into the room. Use light-coloured walls (warm white, cream) to reflect "
                "rather than absorb. Avoid placing tall furniture in front of windows. "
                "Glass doors and internal windows bring light between rooms. "
                "North-facing rooms benefit from warm white paint to compensate for cool light."
            ),
            category="topic", tags=["lighting", "natural", "windows", "mirrors", "bright"],
        ),

        # Layout
        KnowledgeDocument(
            doc_id="topic_layout_focal_point",
            title="Establishing a Focal Point",
            content=(
                "Every room needs one focal point — the first thing your eye lands on when "
                "entering. In a living room: a fireplace, large artwork, or statement furniture "
                "piece. In a bedroom: the bed/headboard. In a dining room: the table or a "
                "feature wall. Arrange other furniture to complement, not compete with, "
                "the focal point. Avoid two equally strong focal points — the eye gets confused."
            ),
            category="topic", tags=["layout", "focal", "point", "arrangement", "room"],
        ),
        KnowledgeDocument(
            doc_id="topic_layout_traffic_flow",
            title="Traffic Flow and Spacing",
            content=(
                "Leave minimum 90cm (36 inches) for main walkways through a room. "
                "60cm (24 inches) for secondary paths. 45cm (18 inches) between coffee table "
                "and sofa. Furniture should never block door swings. "
                "Test your layout by walking through it — if you're sidestepping, it's too tight. "
                "In open-plan spaces, use rugs and furniture groupings to define zones "
                "while maintaining unobstructed paths between them."
            ),
            category="topic", tags=["layout", "traffic", "flow", "spacing", "walkway"],
        ),
        KnowledgeDocument(
            doc_id="topic_layout_zones",
            title="Creating Zones in Open Spaces",
            content=(
                "Use area rugs to define distinct zones: conversation area, dining zone, "
                "reading nook. Each zone gets its own lighting layer. Furniture backs "
                "can serve as soft dividers — a sofa turned perpendicular to the wall "
                "separates living from dining. Shelving units (not full height) function "
                "as room dividers while maintaining visual connection. "
                "Colour temperature can also zone: warm light for relaxation, cooler for work."
            ),
            category="topic", tags=["layout", "zones", "open", "plan", "divider", "rug"],
        ),

        # Materials
        KnowledgeDocument(
            doc_id="topic_materials_mixing",
            title="Mixing Materials for Depth",
            content=(
                "A room with all one material feels flat. Mix at least 3 material families: "
                "hard (wood, metal, stone), soft (fabric, leather, velvet), decorative "
                "(glass, ceramic, woven). Vary texture scale — rough woven rug + smooth "
                "leather sofa + polished metal lamp. The key is maintaining colour cohesion "
                "while varying tactile quality. Each cultural aesthetic has its own "
                "material palette — refer to culture-specific guides for ideal combinations."
            ),
            category="topic", tags=["materials", "texture", "mixing", "depth", "fabric", "wood", "metal"],
        ),
        KnowledgeDocument(
            doc_id="topic_materials_sustainability",
            title="Sustainable Material Choices",
            content=(
                "Bamboo grows 30x faster than hardwood — excellent for furniture and flooring. "
                "Reclaimed wood adds character while reducing environmental impact. "
                "Organic cotton and linen for textiles. Cork for flooring and wall panels — "
                "naturally insulating and renewable. Recycled glass for decorative objects. "
                "Low-VOC paints and finishes for healthier indoor air. "
                "Locally sourced materials reduce transport footprint and support regional craft."
            ),
            category="topic", tags=["materials", "sustainable", "eco", "bamboo", "reclaimed", "organic"],
        ),

        # Small Space Optimization
        KnowledgeDocument(
            doc_id="topic_small_space_essentials",
            title="Essential Small-Space Design Strategies",
            content=(
                "1. Light colours on walls — warm white or soft pastels. "
                "2. Mirrors strategically placed to double visual depth. "
                "3. Multi-functional furniture: storage ottomans, fold-down desks, "
                "murphy beds, nesting tables. "
                "4. Vertical storage — tall bookshelves, wall-mounted shelves, "
                "over-door organizers. "
                "5. Transparent furniture (glass tables, lucite chairs) takes up visual less space. "
                "6. One statement piece instead of many small items. "
                "7. Floating shelves instead of floor-standing cabinets. "
                "8. Consistent flooring throughout to create flow."
            ),
            category="topic", tags=["small", "space", "room", "compact", "optimization", "storage"],
        ),
        KnowledgeDocument(
            doc_id="topic_small_space_illusions",
            title="Visual Tricks for Small Rooms",
            content=(
                "Vertical stripes on walls make ceilings feel higher. "
                "Horizontal stripes make rooms feel wider. "
                "Hang curtains from ceiling height, not window frame — adds visual height. "
                "Use consistent colour for walls and trim to blur boundaries. "
                "Place a rug that extends almost to the walls to make the floor plane feel larger. "
                "Avoid dark colours on more than one wall — use them on a single accent wall. "
                "Furniture raised on legs feels lighter than pieces sitting directly on floor."
            ),
            category="topic", tags=["small", "space", "illusion", "visual", "tricks", "room"],
        ),

        # Aesthetic Comparisons
        KnowledgeDocument(
            doc_id="topic_compare_minimal_vs_royal",
            title="Minimal vs Royal — Design Philosophies Compared",
            content=(
                "Minimal: subtraction, negative space, restraint, monochrome, matte, hidden storage. "
                "Royal: addition, ornamentation, abundance, rich jewel tones, polished/gilded, displayed collections. "
                "They are philosophical opposites — Minimal says 'less is more', Royal says 'more is more'. "
                "Minimal feels modern, calm, zen. Royal feels historic, dramatic, luxurious. "
                "Budget implications: Minimal can be achieved affordably with restraint; "
                "Royal typically requires investment in quality materials and ornamental pieces."
            ),
            category="topic", tags=["compare", "minimal", "royal", "contrast", "philosophy"],
        ),
        KnowledgeDocument(
            doc_id="topic_compare_cultures_overview",
            title="Cross-Cultural Design Comparison Overview",
            content=(
                "Indian Traditional: warm opulence, carved detail, brass, paisley, diwan seating. "
                "Japanese: serene minimalism, wabi-sabi, bamboo, shoji screens, tatami. "
                "Arabic: geometric precision, zellige tile, ornamental metalwork, majlis seating. "
                "Mediterranean: coastal warmth, terracotta, wrought iron, whitewashed plaster. "
                "Scandinavian: functional simplicity, light wood, hygge, clean lines. "
                "African: bold pattern, handcraft, earth tones, woven textures. "
                "Western Modern: sleek polish, steel-glass, asymmetric composition, LED lighting. "
                "Blending tip: pick a primary (80%) and accent (20%) culture for coherence."
            ),
            category="topic", tags=["compare", "culture", "overview", "cross-cultural"],
        ),

        # Room-type Specific
        KnowledgeDocument(
            doc_id="topic_room_living",
            title="Living Room Design Essentials",
            content=(
                "The living room is the gathering hub. Prioritise comfortable seating — "
                "the sofa is the biggest investment. Establish a conversation area: "
                "seats facing each other, coffee table within reach. "
                "Add a reading nook if space allows. Layer lighting: ambient pendant, "
                "floor lamp for reading, accent for art. A media wall or fireplace as focal point. "
                "Rugs should be large enough for all front furniture legs to rest on."
            ),
            category="topic", tags=["living", "room", "lounge", "seating", "sofa"],
        ),
        KnowledgeDocument(
            doc_id="topic_room_bedroom",
            title="Bedroom Design Essentials",
            content=(
                "The bedroom prioritises rest. The bed is the focal point — invest in "
                "a quality mattress and a headboard that matches your theme. "
                "Symmetrical nightstands with matching lamps create balance. "
                "Blackout curtains for sleep quality (sheer inner layer for daytime). "
                "Warm lighting only — 2700K max. Keep technology minimal. "
                "A bench at the foot or a reading chair in the corner adds function. "
                "Storage: built-in wardrobe, under-bed drawers, bedside shelves."
            ),
            category="topic", tags=["bedroom", "bed", "sleep", "nightstand", "headboard"],
        ),
        KnowledgeDocument(
            doc_id="topic_room_kitchen",
            title="Kitchen Design Essentials",
            content=(
                "The work triangle (sink-stove-fridge) should have unobstructed paths. "
                "Counter space: the more the better — minimum 60cm of clear prep area. "
                "Lighting: bright task lighting under cabinets (4000K), pendant over island (3000K). "
                "Materials must be durable and easy to clean: quartz countertops, ceramic tile "
                "backsplash, engineered stone. Open shelving for display, closed cabinets "
                "for storage. A statement backsplash adds personality without clutter."
            ),
            category="topic", tags=["kitchen", "cooking", "cabinet", "counter", "backsplash"],
        ),
        KnowledgeDocument(
            doc_id="topic_room_dining",
            title="Dining Room Design Essentials",
            content=(
                "The table is the centrepiece — shape affects conversation. "
                "Round tables for intimate spaces (up to 6 people). "
                "Rectangular for larger gatherings (8+). "
                "Allow 60cm per person around the table. "
                "A statement pendant or chandelier directly above. "
                "Chair comfort matters more than style — test before buying. "
                "A sideboard or buffet provides storage and serving surface. "
                "Warm lighting (2700-3000K) makes food and faces glow."
            ),
            category="topic", tags=["dining", "table", "chair", "chandelier", "entertaining"],
        ),
        KnowledgeDocument(
            doc_id="topic_room_bathroom",
            title="Bathroom Design Essentials",
            content=(
                "Moisture resistance drives material choice — porcelain tile, natural stone "
                "(sealed), glass, painted moisture-resistant board. "
                "Ventilation is critical — exhaust fan or window. "
                "Lighting: bright vanity lighting (4000K) flanking the mirror at face height. "
                "Storage: medicine cabinet, floating vanity (easier to clean under), "
                "built-in shower niche. Plants that thrive in humidity (fern, pothos) "
                "add life. Heated floors are a luxury worth considering."
            ),
            category="topic", tags=["bathroom", "shower", "vanity", "tile", "moisture"],
        ),

        # Budget
        KnowledgeDocument(
            doc_id="topic_budget_strategy",
            title="Budget-Smart Design Strategy",
            content=(
                "Invest in pieces you touch and use daily: mattress, sofa, dining chairs. "
                "Save on decorative items — thrift stores, DIY, and seasonal swaps. "
                "Paint is the highest-impact, lowest-cost change you can make. "
                "Second-hand solid wood furniture outlasts new particle board. "
                "One quality rug beats three cheap ones. "
                "IKEA + custom hardware = budget designer look. "
                "Plants are the cheapest way to add life and colour. "
                "Budget tiers: low (<$500/room), medium ($500-2000), high ($2000+)."
            ),
            category="topic", tags=["budget", "cost", "affordable", "cheap", "investment", "save"],
        ),
    ]
    return topic_docs


# ─── Knowledge Base Singleton ────────────────────────────────────────

class DesignKnowledgeBase:
    """The unified RoomIX design knowledge base with retrieval."""

    def __init__(self):
        self._retriever = TFIDFRetriever()
        self._load_all()
        self._retriever.build_index()
        logger.info(
            "Design knowledge base ready: %d documents",
            self._retriever.document_count,
        )

    def _load_all(self):
        self._retriever.add_documents(_build_culture_docs())
        self._retriever.add_documents(_build_theme_docs())
        self._retriever.add_documents(_build_topic_docs())

    def search(
        self,
        query: str,
        top_k: int = 3,
        category: str | None = None,
        culture: str | None = None,
        theme: str | None = None,
        tags: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Search the knowledge base. Returns list of {title, content, category, score, metadata}."""
        boost_tags = []
        tag_filter = list(tags) if tags else None

        if culture:
            boost_tags.append(culture.lower().replace(" ", "_"))
        if theme:
            boost_tags.append(theme.lower().replace(" ", "_"))

        results = self._retriever.search(
            query, top_k=top_k,
            category_filter=category,
            tag_filter=tag_filter,
            boost_tags=boost_tags or None,
        )

        return [
            {
                "title": doc.title,
                "content": doc.content,
                "category": doc.category,
                "score": round(score, 3),
                "metadata": doc.metadata,
                "doc_id": doc.doc_id,
            }
            for doc, score in results
        ]

    def get_culture_guide(self, culture: str, aspect: str | None = None) -> list[dict]:
        """Get specific culture guide entries."""
        culture_key = culture.lower().replace(" ", "_")
        tag_filter = [culture_key]
        if aspect:
            tag_filter.append(aspect)

        results = self._retriever.search(
            f"{culture} {aspect or 'design guide'}",
            top_k=5,
            category_filter="culture",
            tag_filter=tag_filter,
        )
        return [
            {"title": doc.title, "content": doc.content, "aspect": doc.metadata.get("aspect")}
            for doc, _ in results
        ]

    def get_theme_guide(self, theme: str, aspect: str | None = None) -> list[dict]:
        """Get specific theme guide entries."""
        theme_key = theme.lower().replace(" ", "_")
        tag_filter = [theme_key]
        if aspect:
            tag_filter.append(aspect)

        results = self._retriever.search(
            f"{theme} {aspect or 'design guide'}",
            top_k=3,
            category_filter="theme",
            tag_filter=tag_filter,
        )
        return [
            {"title": doc.title, "content": doc.content, "aspect": doc.metadata.get("aspect")}
            for doc, _ in results
        ]

    @property
    def document_count(self) -> int:
        return self._retriever.document_count


# ─── Singleton ───────────────────────────────────────────────────────

_kb: DesignKnowledgeBase | None = None


def get_knowledge_base() -> DesignKnowledgeBase:
    global _kb
    if _kb is None:
        _kb = DesignKnowledgeBase()
    return _kb
