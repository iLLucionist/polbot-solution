"""The colour styles of the page of the reference graph (M0-C18 unit S2).

A style sets every colour of the page: the HUD as CSS custom properties, the 3D world
around the network with its glow, and the colours of the documents and of the references
between them. `python -m polbot_corpus.graph_view --style <name>` picks one; `DEFAULT_STYLE`
is the one without the option.
"""

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class PageColours(BaseModel):
    """The colours of the HUD; `accent`, `hot` and `shade` also appear with an opacity."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    accent: str
    hot: str
    ink: str
    muted: str
    shade: str
    track: str
    backdrop: str


class World(BaseModel):
    """The colours and the glow of the 3D world; the page reads them with camelCase names.

    The glow is the bloom pass: only what is brighter than `bloom_threshold` (relative
    luminance, 0 to 1) glows, with `bloom_strength`. A darker palette needs a lower threshold.
    """

    model_config = ConfigDict(
        frozen=True, extra="forbid", alias_generator=to_camel, populate_by_name=True
    )

    background: str
    sky: tuple[str, str, str]
    fog: str
    grid_centre: str
    grid_lines: str
    faded_link: str
    faded_structure: str
    bloom_strength: float
    bloom_threshold: float


class Theme(BaseModel):
    """One style of the page; the first cross colour goes to the pair with most references."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    page: PageColours
    world: World
    document_colours: tuple[str, ...]
    cross_colours: tuple[str, ...]
    structure_colour: str


# The neon style of the first demo (2026-11-29): cyan and pink on a purple night sky.
PURPLE_NIGHT = Theme(
    page=PageColours(
        accent="#4cc9f0",
        hot="#ff2e88",
        ink="#e2f4ff",
        muted="#8094bd",
        shade="#080a1e",
        track="#141b38",
        backdrop="#03040c",
    ),
    world=World(
        background="#02030a",
        sky=("#2b1866", "#0e1446", "#02030a"),
        fog="#0b0a2c",
        grid_centre="#ff2e88",
        grid_lines="#2b3f86",
        faded_link="rgba(120,130,170,0.07)",
        faded_structure="rgba(140,170,255,0.03)",
        bloom_strength=0.5,
        bloom_threshold=0.35,
    ),
    document_colours=("#4cc9f0", "#7dff6a", "#ffb547"),
    cross_colours=("#ff2e88", "#b388ff", "#ffe14d", "#00ffd0", "#ff6b3d", "#ffffff"),
    structure_colour="rgba(140,170,255,0.10)",
)

# PolBot's own style: deep anthracite and deep blue, with the green of the logo as accent
# (`accentColor` in config/teams-app.yaml). The green is darker than the neon of purple
# night (relative luminance 0.29), so the glow starts lower, or most nodes would not glow.
POLBOT = Theme(
    page=PageColours(
        accent="#4ba552",
        hot="#6cb6ff",
        ink="#e6edf3",
        muted="#8b98a8",
        shade="#0e1116",
        track="#1a2130",
        backdrop="#0a0c10",
    ),
    world=World(
        background="#0a0c10",
        sky=("#14284d", "#0c1730", "#0a0c10"),
        fog="#0c1220",
        grid_centre="#4ba552",
        grid_lines="#1d2b4a",
        faded_link="rgba(130,140,155,0.07)",
        faded_structure="rgba(140,160,190,0.03)",
        bloom_strength=0.6,
        bloom_threshold=0.15,
    ),
    document_colours=("#4ba552", "#3fb5a8", "#9fb3c8"),
    cross_colours=("#6cb6ff", "#e6edf3", "#b5e48c", "#3d8bfd", "#7ee0d6", "#ffd479"),
    structure_colour="rgba(140,170,200,0.10)",
)

THEMES = {"purple-night": PURPLE_NIGHT, "polbot": POLBOT}
DEFAULT_STYLE = "polbot"
