"""Tests for the FastAPI web backend and query endpoints."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from lastarctoolkit.database import configure_database, populate_database
from lastarctoolkit.shared.database_query import ElementType
from lastarctoolkit.web.backend import app, create_app


def _seed_sample_db():
    configure_database("sqlite://")
    return populate_database(
        {
            "monsters": [
                {
                    "name": "Goblin Scout",
                    "header": {
                        "cr": "1/2",
                        "size": "Small",
                        "type": "humanoid",
                        "alignment": "chaotic evil",
                        "level": "1",
                        "description": "A sneaky cave dweller.",
                    },
                },
                {
                    "name": "Owlbear",
                    "header": {
                        "cr": "4",
                        "size": "Large",
                        "type": "magical beast",
                        "alignment": "neutral",
                        "level": "5",
                        "description": "A ferocious feathered predator.",
                    },
                },
                {
                    "name": "Skeleton Knight",
                    "header": {
                        "cr": "4",
                        "size": "Medium",
                        "type": "undead",
                        "alignment": "lawful evil",
                        "level": "4",
                        "description": "An armoured skeletal warrior.",
                    },
                },
            ],
            "races": [
                {
                    "name": "Dwarven",
                    "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
                    "traits": [{"name": "Hardy", "description": "+1 to defences."}],
                },
                {
                    "name": "Hume",
                    "metadata": {"attribute_adjustments": "+2 Any"},
                    "traits": [{"name": "Versatile", "description": "Extra skill."}],
                },
            ],
            "classes": [
                {
                    "name": "Bard",
                    "description": "Support allies through song.",
                    "hit_points": "24+Vit modifier.",
                    "mana_points": "6+Mnd modifier.",
                    "initiative": "1d6.",
                },
                {
                    "name": "Warrior",
                    "description": "Frontline martial fighter.",
                    "hit_points": "30+Vit modifier.",
                    "mana_points": "2+Mnd modifier.",
                    "initiative": "1d8.",
                },
            ],
            "equipage": [
                {
                    "name": "Battleaxe",
                    "category": "Axes",
                    "cost": "400",
                    "availability": "Common",
                    "description": "A heavy war axe.",
                    "bulk": "Takes up 1 bulk",
                },
                {
                    "name": "Elixir",
                    "category": "Alchemical Items",
                    "cost": "1000",
                    "availability": "Rare",
                    "description": "Restores HP and MP.",
                },
            ],
            "skills": [
                {
                    "name": "Acrobatics",
                    "attribute": "Agi",
                    "trained_only": False,
                    "armour_check_penalty": True,
                    "description": "Keep balance and tumble.",
                },
                {
                    "name": "Spellcraft",
                    "attribute": "Int",
                    "trained_only": True,
                    "armour_check_penalty": False,
                    "description": "Identify spells and magick.",
                },
            ],
            "technicks": [
                {
                    "name": "Cleave",
                    "description": "Strike an adjacent foe.",
                    "prerequisites": ["Power Attack"],
                    "special": "Once per round.",
                },
                {
                    "name": "Power Attack",
                    "description": "Trade accuracy for melee damage.",
                    "prerequisites": ["Str 13"],
                    "special": "Doubled with two-handed weapons.",
                },
            ],
            "magick": {
                "schools": [
                    {
                        "name": "Green Magick",
                        "description": "Terrestrial magick.",
                    },
                    {
                        "name": "White Magick",
                        "description": "Restorative magick.",
                    },
                ],
                "spells": [
                    {
                        "name": "Boulder",
                        "school": "Green Magick",
                        "mp_cost": 6,
                        "description": "Hurl a boulder.",
                        "time": "Primary Action",
                        "target": "One creature.",
                        "check": "Make a Spellcraft check.",
                        "dc_effects": [
                            {"dc": 15, "description": "2d6 blunt damage."}
                        ],
                        "special": "Stuns on secondary effect.",
                    },
                    {
                        "name": "Cure",
                        "school": "White Magick",
                        "mp_cost": 4,
                        "description": "Restore hit points.",
                        "time": "Primary Action",
                        "target": "One ally.",
                        "check": "Make a Spellcraft check.",
                        "dc_effects": [
                            {"dc": 15, "description": "Heal 2d6 HP."}
                        ],
                        "special": "",
                    },
                ],
                "high_arcana": [
                    {
                        "name": "Adamant Spell",
                        "description": "Ignore Break Gauge penalties.",
                    }
                ],
            },
            "performances": [
                {
                    "name": "Mage's Ballad",
                    "description": "Restore allies' MP.",
                    "check": "Make a Perform check.",
                    "dc_effects": [{"dc": 15, "description": "1 MP restored."}],
                    "special": "Mind effect.",
                },
                {
                    "name": "Savage Scherzo",
                    "description": "A blustering tune.",
                    "check": "Make a Perform check vs Will.",
                    "dc_effects": [
                        {"dc": 20, "description": "1d4 unaspected damage."}
                    ],
                    "special": "Sonic effect.",
                },
            ],
        },
        source_name="demo.pdf",
    )


def test_query_schema_endpoint_lists_all_elements() -> None:
    """GET /v1/api/query/schema returns allowed_filters and sort_fields for every ElementType."""

    client = TestClient(app)
    response = client.get("/v1/api/query/schema")

    assert response.status_code == 200
    payload = response.json()
    assert payload.get("pagination") == {
        "default_limit": 10,
        "max_limit": 20,
        "min_limit": 1,
        "default_offset": 0,
    }
    assert "elements" in payload
    elements = payload["elements"]

    for elem in ElementType:
        assert elem.value in elements
        assert "allowed_filters" in elements[elem.value]
        assert "sort_fields" in elements[elem.value]
        assert "id" in elements[elem.value]["sort_fields"]


def test_query_endpoint_filters_sorts_and_paginates_across_elements() -> None:
    """GET /v1/api/query supports filtering, sorting, pagination, and blank form parameters."""

    book = _seed_sample_db()
    client = TestClient(app)

    # Monsters query + blank parameters ignored
    res = client.get(
        "/v1/api/query",
        params={
            "type": "monsters",
            "cr": "4",
            "size": "Medium",
            "query": "",
            "alignment": "   ",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["type"] == "monsters"
    assert data["count"] == 1
    assert [m["name"] for m in data["results"]] == ["Skeleton Knight"]

    # Sorting and pagination with alias 'monster' and source_id
    page_res = client.get(
        "/v1/api/query",
        params={
            "type": "monster",
            "source_id": str(book.uuid),
            "sort_by": "name",
            "sort_order": "desc",
            "limit": "1",
            "offset": "1",
        },
    )
    assert page_res.status_code == 200
    assert [m["name"] for m in page_res.json()["results"]] == ["Owlbear"]

    # Skills boolean filter
    skill_res = client.get(
        "/v1/api/query",
        params={
            "type": "skills",
            "attribute": "int",
            "trained_only": "true",
        },
    )
    assert skill_res.status_code == 200
    assert [s["name"] for s in skill_res.json()["results"]] == ["Spellcraft"]

    # Magick integer filter
    magick_res = client.get(
        "/v1/api/query",
        params={
            "type": "spells",
            "school": "green",
            "mp_cost": "6",
        },
    )
    assert magick_res.status_code == 200
    assert magick_res.json()["type"] == "magick"
    assert [m["name"] for m in magick_res.json()["results"]] == ["Boulder"]

    # Equipage, classes, races, technicks, performances
    eq_res = client.get(
        "/v1/api/query",
        params={"type": "equipage", "category": "axes"},
    )
    assert eq_res.status_code == 200
    assert [e["name"] for e in eq_res.json()["results"]] == ["Battleaxe"]


def test_query_endpoint_validation_errors() -> None:
    """GET /v1/api/query returns 400 for missing/invalid type, unsupported filters, or bad parameter types."""

    _seed_sample_db()
    client = TestClient(app)

    missing_type = client.get("/v1/api/query")
    assert missing_type.status_code == 400
    assert "Missing required query parameter 'type'" in missing_type.json()["detail"]

    bad_type = client.get("/v1/api/query", params={"type": "dragons"})
    assert bad_type.status_code == 400
    assert "Unsupported element type" in bad_type.json()["detail"]

    unsupported_filter = client.get(
        "/v1/api/query", params={"type": "races", "cr": "4"}
    )
    assert unsupported_filter.status_code == 400
    assert "Unsupported filter(s) for 'races': cr" in unsupported_filter.json()["detail"]

    bad_sort = client.get(
        "/v1/api/query", params={"type": "races", "sort_by": "cr"}
    )
    assert bad_sort.status_code == 400
    assert "Unsupported sort_by 'cr'" in bad_sort.json()["detail"]

    bad_int = client.get(
        "/v1/api/query", params={"type": "magick", "mp_cost": "not-an-int"}
    )
    assert bad_int.status_code == 400
    assert "Invalid integer for 'mp_cost'" in bad_int.json()["detail"]

    bad_bool = client.get(
        "/v1/api/query", params={"type": "skills", "trained_only": "maybe"}
    )
    assert bad_bool.status_code == 400
    assert "Invalid boolean for 'trained_only'" in bad_bool.json()["detail"]

    bad_uuid = client.get(
        "/v1/api/query", params={"type": "races", "source_id": "not-a-uuid"}
    )
    assert bad_uuid.status_code == 400
    assert "Invalid UUID for 'source_id'" in bad_uuid.json()["detail"]

    exceed_limit = client.get(
        "/v1/api/query", params={"type": "monsters", "limit": "21"}
    )
    assert exceed_limit.status_code == 400
    assert "limit must be between 1 and 20" in exceed_limit.json()["detail"]

    zero_limit = client.get(
        "/v1/api/query", params={"type": "monsters", "limit": "0"}
    )
    assert zero_limit.status_code == 400
    assert "limit must be between 1 and 20" in zero_limit.json()["detail"]


def test_spa_serving_and_fallback(tmp_path: Path) -> None:
    """create_app serves fallback status when dist is missing and serves index.html when present."""

    missing_dist_app = create_app(frontend_dist_dir=tmp_path / "nonexistent")
    missing_client = TestClient(missing_dist_app)

    fallback_res = missing_client.get("/")
    assert fallback_res.status_code == 200
    assert fallback_res.json()["status"] == "ok"

    api_404 = missing_client.get("/v1/api/unknown")
    assert api_404.status_code == 404

    # Create mock built SPA dist directory
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><title>LastArc</title>")
    (assets_dir / "app.js").write_text("console.log('ready');")

    built_app = create_app(frontend_dist_dir=dist_dir)
    built_client = TestClient(built_app)

    index_res = built_client.get("/")
    assert index_res.status_code == 200
    assert "<title>LastArc</title>" in index_res.text

    deep_link_res = built_client.get("/query")
    assert deep_link_res.status_code == 200
    assert "<title>LastArc</title>" in deep_link_res.text

    asset_res = built_client.get("/assets/app.js")
    assert asset_res.status_code == 200
    assert "console.log('ready');" in asset_res.text


def test_pyproject_fastapi_entrypoint_resolves() -> None:
    """FastAPI CLI resolves the entrypoint configured in pyproject.toml."""

    from fastapi_cli.config import FastAPIConfig

    config = FastAPIConfig.resolve()
    assert config.entrypoint == "lastarctoolkit.web.backend.app:app"


def test_settings_parsing_and_is_debug(
    monkeypatch,
    tmp_path: Path,
) -> None:
    """Settings loads values from an env file and environment variables and computes is_debug."""

    from lastarctoolkit.shared.settings import Settings

    env_file = tmp_path / "custom.env"
    env_file.write_text(
        "\n".join(
            [
                'APP_NAME="CustomLastArc"',
                'APP_HOST="0.0.0.0"',
                "APP_PORT=9090",
                "APP_DEBUG=false",
                'LASTARC_DATABASE_URL="   "',
                "LASTARC_DB_POOL_SIZE=8",
                "LASTARC_DB_MAX_OVERFLOW=16",
                "LASTARC_DB_POOL_TIMEOUT=45.5",
                "LASTARC_DB_POOL_RECYCLE=900",
                "LASTARC_DB_POOL_PRE_PING=false",
                "LASTARC_DB_POOL_USE_LIFO=true",
                "LASTARC_DB_ECHO_POOL=debug",
            ]
        )
    )

    for key in (
        "APP_NAME",
        "APP_HOST",
        "APP_PORT",
        "APP_DEBUG",
        "FASTAPI_ENV",
        "LASTARC_DATABASE_URL",
        "LASTARC_DB_POOL_SIZE",
        "LASTARC_DB_MAX_OVERFLOW",
        "LASTARC_DB_POOL_TIMEOUT",
        "LASTARC_DB_POOL_RECYCLE",
        "LASTARC_DB_POOL_PRE_PING",
        "LASTARC_DB_POOL_USE_LIFO",
        "LASTARC_DB_ECHO_POOL",
    ):
        monkeypatch.delenv(key, raising=False)

    loaded = Settings(_env_file=env_file)
    assert loaded.app_name == "CustomLastArc"
    assert loaded.app_host == "0.0.0.0"
    assert loaded.app_port == 9090
    assert loaded.app_debug is False
    assert loaded.is_debug is False
    assert loaded.lastarc_database_url is None
    assert loaded.lastarc_db_pool_size == 8
    assert loaded.lastarc_db_max_overflow == 16
    assert loaded.lastarc_db_pool_timeout == 45.5
    assert loaded.lastarc_db_pool_recycle == 900
    assert loaded.lastarc_db_pool_pre_ping is False
    assert loaded.lastarc_db_pool_use_lifo is True
    assert loaded.lastarc_db_echo_pool == "debug"

    # FASTAPI_ENV=development enables is_debug even when APP_DEBUG=false
    monkeypatch.setenv("FASTAPI_ENV", "development")
    assert loaded.is_debug is True

    # APP_DEBUG=true enables is_debug even when FASTAPI_ENV is production
    monkeypatch.setenv("FASTAPI_ENV", "production")
    debug_loaded = Settings(_env_file=env_file, app_debug=True)
    assert debug_loaded.is_debug is True


def test_docs_endpoints_disabled_outside_debug_and_enabled_in_debug(
    tmp_path: Path,
) -> None:
    """create_app disables /docs, /redoc, and /openapi.json when debug=False and enables them when debug=True."""

    dist_dir = tmp_path / "dist"
    dist_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><title>LastArc</title>")

    prod_app = create_app(frontend_dist_dir=dist_dir, debug=False)
    prod_client = TestClient(prod_app)

    for doc_path in ("/docs", "/docs/oauth2-redirect", "/redoc", "/openapi.json"):
        res = prod_client.get(doc_path)
        assert res.status_code == 404

    dev_app = create_app(frontend_dist_dir=dist_dir, debug=True)
    dev_client = TestClient(dev_app)

    assert dev_client.get("/docs").status_code == 200
    assert dev_client.get("/redoc").status_code == 200
    assert dev_client.get("/openapi.json").status_code == 200


def test_web_cli_defaults_use_settings_host_and_port() -> None:
    """configure_web_cli_defaults wires settings.app_host and settings.app_port into web dev and web run."""

    from fastapi_cli.cli import dev, run

    from lastarctoolkit.cli.commands.web import configure_web_cli_defaults
    from lastarctoolkit.shared.settings import Settings, settings

    try:
        custom_settings = Settings(_env_file=None, app_host="127.0.0.5", app_port=8765)
        configure_web_cli_defaults(custom_settings)
        assert dev.__kwdefaults__ is not None
        assert run.__kwdefaults__ is not None
        assert dev.__kwdefaults__["host"] == "127.0.0.5"
        assert dev.__kwdefaults__["port"] == 8765
        assert run.__kwdefaults__["host"] == "127.0.0.5"
        assert run.__kwdefaults__["port"] == 8765
    finally:
        configure_web_cli_defaults(settings)
