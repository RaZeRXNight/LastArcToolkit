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
        "max_limit": 15,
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
    eq_results = eq_res.json()["results"]
    assert [e["name"] for e in eq_results] == ["Battleaxe"]
    assert isinstance(eq_results[0]["id"], int)
    assert eq_results[0]["source_id"] == str(book.uuid)


def test_query_endpoint_returns_id_and_source_id_for_duplicate_names() -> None:
    """GET /v1/api/query exposes distinct id/source_id for same-named entries across books and filters by source_id."""

    book_one = _seed_sample_db()
    book_two = populate_database(
        {
            "technicks": [
                {"name": "Cleave", "description": "Second book variant."}
            ],
            "performances": [
                {"name": "Mage's Ballad", "description": "Second book variant."}
            ],
            "magick": {
                "schools": [{"name": "Green Magick", "description": "Earth"}],
                "spells": [
                    {
                        "name": "Boulder",
                        "school": "Green Magick",
                        "mp_cost": 6,
                        "description": "Second book variant.",
                    }
                ],
            },
        },
        source_name="Atlas Supplement",
    )

    client = TestClient(app)

    for elem_type, expected_name in (
        ("technicks", "Cleave"),
        ("performances", "Mage's Ballad"),
        ("magick", "Boulder"),
    ):
        all_res = client.get(
            "/v1/api/query",
            params={"type": elem_type, "sort_by": "name", "sort_order": "asc"},
        )
        assert all_res.status_code == 200
        items = [r for r in all_res.json()["results"] if r["name"] == expected_name]
        assert len(items) == 2
        assert len({item["id"] for item in items}) == 2
        assert {item["source_id"] for item in items} == {
            str(book_one.uuid),
            str(book_two.uuid),
        }

        filtered_res = client.get(
            "/v1/api/query",
            params={"type": elem_type, "source_id": str(book_two.uuid)},
        )
        assert filtered_res.status_code == 200
        filtered_items = filtered_res.json()["results"]
        assert len(filtered_items) == 1
        assert filtered_items[0]["name"] == expected_name
        assert filtered_items[0]["source_id"] == str(book_two.uuid)


def test_query_endpoint_supports_multiple_source_ids() -> None:
    """GET /v1/api/query accepts repeated and comma-separated source_id UUIDs and validates each."""

    book_one = _seed_sample_db()
    book_two = populate_database(
        {
            "monsters": [
                {
                    "name": "Ahriman",
                    "header": {"cr": "5", "size": "Medium", "type": "fiend"},
                }
            ]
        },
        source_name="Bestiary II",
    )
    book_three = populate_database(
        {
            "monsters": [
                {
                    "name": "Behemoth",
                    "header": {"cr": "9", "size": "Huge", "type": "beast"},
                }
            ]
        },
        source_name="Bestiary III",
    )

    client = TestClient(app)

    # Repeated source_id parameters
    repeated_res = client.get(
        "/v1/api/query",
        params=[
            ("type", "monsters"),
            ("source_id", str(book_two.uuid)),
            ("source_id", str(book_three.uuid)),
            ("sort_by", "name"),
        ],
    )
    assert repeated_res.status_code == 200
    assert [m["name"] for m in repeated_res.json()["results"]] == [
        "Ahriman",
        "Behemoth",
    ]

    # Comma-separated source_id parameter
    csv_res = client.get(
        "/v1/api/query",
        params={
            "type": "monsters",
            "source_id": f"{book_one.uuid},{book_three.uuid}",
            "sort_by": "name",
        },
    )
    assert csv_res.status_code == 200
    names = [m["name"] for m in csv_res.json()["results"]]
    assert "Goblin Scout" in names
    assert "Behemoth" in names
    assert "Ahriman" not in names

    # Invalid UUID inside comma-separated list returns 400
    bad_multi = client.get(
        "/v1/api/query",
        params={
            "type": "monsters",
            "source_id": f"{book_one.uuid},not-a-uuid",
        },
    )
    assert bad_multi.status_code == 400
    assert "Invalid UUID for 'source_id'" in bad_multi.json()["detail"]

    # Empty source_id values are ignored and return all sources
    empty_res = client.get(
        "/v1/api/query",
        params={"type": "monsters", "source_id": " , ", "sort_by": "name"},
    )
    assert empty_res.status_code == 200
    assert len(empty_res.json()["results"]) == 5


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
        "/v1/api/query", params={"type": "monsters", "limit": "16"}
    )
    assert exceed_limit.status_code == 400
    assert "limit must be between 1 and 15" in exceed_limit.json()["detail"]

    zero_limit = client.get(
        "/v1/api/query", params={"type": "monsters", "limit": "0"}
    )
    assert zero_limit.status_code == 400
    assert "limit must be between 1 and 15" in zero_limit.json()["detail"]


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


def test_auth_endpoints_signup_signin_session_and_signout() -> None:
    """Auth endpoints handle email sign-up, sign-in, session inspection, and sign-out."""

    _seed_sample_db()
    client = TestClient(app)

    # Unauthenticated session returns null user and session
    anon_res = client.get("/v1/api/auth/get-session")
    assert anon_res.status_code == 200
    assert anon_res.headers.get("cache-control") == "no-store"
    assert anon_res.json() == {"user": None, "session": None}

    # Sign up new user
    signup_res = client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "Ramza@Ivalice.org",
            "password": "heretic-password",
            "name": "Ramza Beoulve",
        },
    )
    assert signup_res.status_code == 201
    signup_data = signup_res.json()
    signup_token = signup_data["token"]
    assert signup_data["user"]["email"] == "ramza@ivalice.org"
    assert signup_data["user"]["name"] == "Ramza Beoulve"
    assert signup_token
    assert "better-auth.session_token" in signup_res.cookies

    # Duplicate sign-up returns 400
    dup_res = client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "ramza@ivalice.org",
            "password": "heretic-password",
        },
    )
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # Session is active via cookie or Bearer token, and does not leak raw token on get-session/me
    me_res = client.get("/v1/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.headers.get("cache-control") == "no-store"
    assert me_res.json()["user"]["email"] == "ramza@ivalice.org"
    assert "token" not in me_res.json()["session"]

    # Sign out clears session
    out_res = client.post("/v1/api/auth/sign-out")
    assert out_res.status_code == 200
    assert out_res.json() == {"success": True}

    after_out = client.get("/v1/api/auth/get-session")
    assert after_out.status_code == 200
    assert after_out.json() == {"user": None, "session": None}

    revoked_bearer_client = TestClient(app)
    after_out_bearer = revoked_bearer_client.get(
        "/v1/api/auth/get-session",
        headers={"Authorization": f"Bearer {signup_token}"},
    )
    assert after_out_bearer.status_code == 200
    assert after_out_bearer.json() == {"user": None, "session": None}

    # Invalid password returns 401
    bad_login = client.post(
        "/v1/api/auth/sign-in/email",
        json={"email": "ramza@ivalice.org", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    # Valid sign-in issues new token
    signin_res = client.post(
        "/v1/api/auth/sign-in/email",
        json={"email": "ramza@ivalice.org", "password": "heretic-password"},
    )
    assert signin_res.status_code == 200
    token = signin_res.json()["token"]

    # Bearer token works on a fresh client without cookies
    bearer_client = TestClient(app)
    bearer_me = bearer_client.get(
        "/v1/api/auth/get-session",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert bearer_me.status_code == 200
    assert bearer_me.json()["user"]["name"] == "Ramza Beoulve"


def test_characters_campaigns_and_encounters_endpoints_workflow() -> None:
    """Characters, Campaigns, Books, and Encounters endpoints support full CRUD, permissions, and tracker state."""

    book = _seed_sample_db()
    gm_client = TestClient(app)
    player_client = TestClient(app)
    anon_client = TestClient(app)

    # Books endpoint
    books_res = anon_client.get("/v1/api/books")
    assert books_res.status_code == 200
    assert books_res.json()["count"] == 1
    assert books_res.json()["results"][0]["uuid"] == str(book.uuid)
    assert books_res.json()["results"][0]["name"] == "demo.pdf"

    # Register GM and Player
    gm_signup = gm_client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "gm@ivalice.org",
            "password": "gm-password-123",
            "name": "GM Orlandeau",
        },
    )
    assert gm_signup.status_code == 201
    gm_user_id = gm_signup.json()["user"]["id"]

    player_signup = player_client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "agrias@ivalice.org",
            "password": "player-password-123",
            "name": "Agrias",
        },
    )
    assert player_signup.status_code == 201
    player_user_id = player_signup.json()["user"]["id"]

    # Unauthenticated access to characters, campaigns, and encounters rejected
    assert anon_client.get("/v1/api/characters").status_code == 401
    assert anon_client.get("/v1/api/campaigns").status_code == 401
    assert anon_client.get("/v1/api/encounters").status_code == 401
    assert (
        anon_client.post(
            "/v1/api/encounters", json={"name": "Anon Encounter"}
        ).status_code
        == 401
    )

    # Player creates a Character
    char_res = player_client.post(
        "/v1/api/characters",
        json={
            "name": "Agrias Oaks",
            "level": 4,
            "max_hp": 44,
            "max_mp": 16,
            "init_bonus": "+3",
        },
    )
    assert char_res.status_code == 201
    char_id = char_res.json()["id"]
    assert char_res.json()["level"] == 4

    # Player updates Character
    patch_char = player_client.patch(
        f"/v1/api/characters/{char_id}",
        json={"level": 5, "max_hp": 50},
    )
    assert patch_char.status_code == 200
    assert patch_char.json()["level"] == 5
    assert patch_char.json()["max_hp"] == 50

    # Nonexistent race_id or class_id returns 400
    assert (
        player_client.post(
            "/v1/api/characters",
            json={"name": "Bad Race", "race_id": 999999},
        ).status_code
        == 400
    )
    assert (
        player_client.patch(
            f"/v1/api/characters/{char_id}",
            json={"class_id": 999999},
        ).status_code
        == 400
    )

    # GM cannot edit Player's character directly
    assert (
        gm_client.patch(
            f"/v1/api/characters/{char_id}", json={"level": 1}
        ).status_code
        == 403
    )

    # GM creates a Campaign (defaults to enabling existing books)
    camp_res = gm_client.post(
        "/v1/api/campaigns",
        json={
            "name": "War of the Lions",
            "description": "Tactical campaign across Ivalice.",
            "public": True,
        },
    )
    assert camp_res.status_code == 201
    camp_data = camp_res.json()
    campaign_id = camp_data["campaign_id"]
    assert camp_data["creator_id"] == gm_user_id
    assert len(camp_data["sources"]) == 1
    assert camp_data["sources"][0]["book_id"] == str(book.uuid)
    assert camp_data["sources"][0]["enabled"] is True

    # Player cannot edit GM's campaign details
    assert (
        player_client.patch(
            f"/v1/api/campaigns/{campaign_id}", json={"name": "Hijacked"}
        ).status_code
        == 403
    )

    # GM cannot attach Player's character without Player's authorization (IDOR protection)
    assert (
        gm_client.post(
            f"/v1/api/campaigns/{campaign_id}/characters",
            json={"character_id": char_id, "active": True},
        ).status_code
        == 403
    )

    # Player adds their character to the public campaign
    join_res = player_client.post(
        f"/v1/api/campaigns/{campaign_id}/characters",
        json={"character_id": char_id, "active": True},
    )
    assert join_res.status_code == 200
    assert len(join_res.json()["characters"]) == 1
    assert join_res.json()["characters"][0]["character_id"] == char_id
    assert join_res.json()["characters"][0]["user_id"] == player_user_id
    assert join_res.json()["characters"][0]["active"] is True

    # Once Player has joined, GM can toggle active status on the existing campaign character
    toggle_inactive_res = gm_client.post(
        f"/v1/api/campaigns/{campaign_id}/characters",
        json={"character_id": char_id, "active": False},
    )
    assert toggle_inactive_res.status_code == 200
    assert toggle_inactive_res.json()["characters"][0]["active"] is False

    toggle_active_res = gm_client.post(
        f"/v1/api/campaigns/{campaign_id}/characters",
        json={"character_id": char_id, "active": True},
    )
    assert toggle_active_res.status_code == 200
    assert toggle_active_res.json()["characters"][0]["active"] is True

    # Query encounter monsters for campaign
    monsters_res = gm_client.get(
        "/v1/api/encounters/monsters",
        params={"campaign_id": campaign_id, "cr": "4"},
    )
    assert monsters_res.status_code == 200
    monsters_list = monsters_res.json()["results"]
    assert len(monsters_list) == 2
    owlbear = next(m for m in monsters_list if m["name"] == "Owlbear")
    skeleton = next(m for m in monsters_list if m["name"] == "Skeleton Knight")
    assert "id" in owlbear
    assert owlbear["source_id"] == str(book.uuid)

    # Stateless encounter difficulty calculation
    calc_res = anon_client.post(
        "/v1/api/encounters/calculate",
        json={
            "player_count": 4,
            "player_levels": [5, 5, 5, 5],
            "monsters": [
                {"monster_id": owlbear["id"], "count": 2},
                {"monster_id": skeleton["id"], "count": 1},
            ],
        },
    )
    assert calc_res.status_code == 200
    calc_data = calc_res.json()
    assert calc_data["total_monsters"] == 3
    assert calc_data["total_cr"] == 12.0
    assert calc_data["encounter_score"] == 4.0
    assert calc_data["effective_apl"] == 5.0
    assert calc_data["is_balanced"] is True
    assert calc_data["difficulty"] == "easy"

    # Unbounded player_count is rejected by request validation
    bad_calc = anon_client.post(
        "/v1/api/encounters/calculate",
        json={"player_count": 100000},
    )
    assert bad_calc.status_code == 422

    # String-valued header in calculate request is rejected with client validation error
    bad_header_calc = anon_client.post(
        "/v1/api/encounters/calculate",
        json={
            "player_count": 4,
            "monsters": [{"name": "Broken", "header": "invalid-header"}],
        },
    )
    assert bad_header_calc.status_code == 422

    # Duplicate monster_id entries in calculate request aggregate and clamp to MAX_MONSTER_COUNT (100)
    clamped_calc = anon_client.post(
        "/v1/api/encounters/calculate",
        json={
            "player_count": 4,
            "monsters": [
                {"monster_id": owlbear["id"], "count": 60},
                {"monster_id": owlbear["id"], "count": 60},
            ],
        },
    )
    assert clamped_calc.status_code == 200
    assert clamped_calc.json()["total_monsters"] == 100

    # GM creates an Encounter linked to the Campaign
    enc_res = gm_client.post(
        "/v1/api/encounters",
        json={
            "name": "Dorter Trade City Ambush",
            "summary": "Skeletons and Owlbear in the alley.",
            "player_count": 4,
            "player_levels": [5, 5, 5, 5],
            "campaign_id": campaign_id,
            "monsters": [
                {"monster_id": owlbear["id"], "count": 1},
                {"monster_id": skeleton["id"], "count": 2},
            ],
        },
    )
    assert enc_res.status_code == 201
    enc_data = enc_res.json()
    encounter_id = enc_data["id"]
    assert enc_data["campaign_ids"] == [campaign_id]
    assert enc_data["difficulty"]["total_monsters"] == 3
    assert enc_data["state"]["status"] == "building"

    # Unauthenticated encounter access is rejected (401); non-creator cannot modify encounter (403)
    assert anon_client.get(f"/v1/api/encounters/{encounter_id}").status_code == 401
    assert anon_client.get(f"/v1/api/encounters/{encounter_id}/state").status_code == 401
    assert player_client.get(f"/v1/api/encounters/{encounter_id}").status_code == 200
    assert (
        player_client.put(
            f"/v1/api/encounters/{encounter_id}", json={"name": "Hijacked"}
        ).status_code
        == 403
    )

    # Player cannot attach GM's encounter to Player's own campaign
    player_camp = player_client.post(
        "/v1/api/campaigns",
        json={"name": "Player Campaign", "public": False},
    ).json()
    assert (
        player_client.post(
            f"/v1/api/campaigns/{player_camp['campaign_id']}/encounters",
            json={"encounter_id": encounter_id},
        ).status_code
        == 403
    )
    player_client.delete(f"/v1/api/campaigns/{player_camp['campaign_id']}")

    # Start combat tracker state (expands 1 Owlbear + 2 Skeleton Knights + 1 active Campaign Character)
    start_res = gm_client.post(
        f"/v1/api/encounters/{encounter_id}/state/start",
        json={"include_campaign_characters": True, "roll_initiative": False},
    )
    assert start_res.status_code == 200
    state_data = start_res.json()
    assert state_data["status"] == "active"
    assert state_data["round_number"] == 1
    assert len(state_data["combatants"]) == 4
    combatant_names = {c["name"] for c in state_data["combatants"]}
    assert combatant_names == {
        "Agrias Oaks",
        "Owlbear",
        "Skeleton Knight #1",
        "Skeleton Knight #2",
    }

    # Update combat tracker state (advance round & turn) with explicit revision
    update_state_res = gm_client.put(
        f"/v1/api/encounters/{encounter_id}/state",
        json={
            "round_number": 2,
            "active_turn_index": 1,
            "status": "paused",
            "revision": 5,
        },
    )
    assert update_state_res.status_code == 200
    assert update_state_res.json()["round_number"] == 2
    assert update_state_res.json()["active_turn_index"] == 1
    assert update_state_res.json()["status"] == "paused"
    assert update_state_res.json()["revision"] == 5

    # Stale POST /state/start or PUT /state with older/equal revision is rejected with 409
    stale_start_res = gm_client.post(
        f"/v1/api/encounters/{encounter_id}/state/start",
        json={
            "include_campaign_characters": True,
            "roll_initiative": False,
            "revision": 4,
        },
    )
    assert stale_start_res.status_code == 409
    stale_put_res = gm_client.put(
        f"/v1/api/encounters/{encounter_id}/state",
        json={"round_number": 1, "status": "active", "revision": 5},
    )
    assert stale_put_res.status_code == 409
    # Verify persisted state was not overwritten by stale requests
    state_check = gm_client.get(f"/v1/api/encounters/{encounter_id}/state")
    assert state_check.status_code == 200
    assert state_check.json()["round_number"] == 2
    assert state_check.json()["status"] == "paused"
    assert state_check.json()["revision"] == 5

    # Update encounter roster & summary
    put_enc = gm_client.put(
        f"/v1/api/encounters/{encounter_id}",
        json={
            "name": "Dorter Rooftops",
            "summary": "Updated summary.",
            "monsters": [{"monster_id": owlbear["id"], "count": 2}],
        },
    )
    assert put_enc.status_code == 200
    assert put_enc.json()["name"] == "Dorter Rooftops"
    assert put_enc.json()["difficulty"]["total_monsters"] == 2

    # Campaign detail reflects the updated encounter state & monster count
    camp_detail = gm_client.get(f"/v1/api/campaigns/{campaign_id}")
    assert camp_detail.status_code == 200
    assert len(camp_detail.json()["encounters"]) == 1
    assert camp_detail.json()["encounters"][0]["status"] == "paused"
    assert camp_detail.json()["encounters"][0]["total_monsters"] == 2

    # Toggle campaign source off -> monster query for campaign returns empty
    disable_src = gm_client.put(
        f"/v1/api/campaigns/{campaign_id}/sources",
        json={"sources": [{"book_id": str(book.uuid), "enabled": False}]},
    )
    assert disable_src.status_code == 200
    assert disable_src.json()["sources"][0]["enabled"] is False

    empty_monsters = gm_client.get(
        "/v1/api/encounters/monsters",
        params={"campaign_id": campaign_id},
    )
    assert empty_monsters.status_code == 200
    assert empty_monsters.json()["count"] == 0

    # Detach encounter, remove character, delete encounter, delete campaign, delete character
    detach_res = gm_client.delete(
        f"/v1/api/campaigns/{campaign_id}/encounters/{encounter_id}"
    )
    assert detach_res.status_code == 200
    assert detach_res.json()["encounters"] == []

    rem_char_res = player_client.delete(
        f"/v1/api/campaigns/{campaign_id}/characters/{char_id}"
    )
    assert rem_char_res.status_code == 200
    assert rem_char_res.json()["characters"] == []

    # After removal, GM cannot re-add Player's character without Player's consent
    assert (
        gm_client.post(
            f"/v1/api/campaigns/{campaign_id}/characters",
            json={"character_id": char_id, "active": True},
        ).status_code
        == 403
    )

    del_enc = gm_client.delete(f"/v1/api/encounters/{encounter_id}")
    assert del_enc.status_code == 200
    assert del_enc.json()["deleted"] is True

    del_camp = gm_client.delete(f"/v1/api/campaigns/{campaign_id}")
    assert del_camp.status_code == 200
    assert del_camp.json()["deleted"] is True

    del_char = player_client.delete(f"/v1/api/characters/{char_id}")
    assert del_char.status_code == 200
    assert del_char.json()["deleted"] is True


def test_character_builder_options_calculate_roll_and_campaign_sheet_visibility() -> None:
    """Character builder endpoints return options, roll 2d6 pairs, calculate sheets, and allow campaign members to view sheets."""

    book = _seed_sample_db()
    gm_client = TestClient(app)
    player_client = TestClient(app)
    outsider_client = TestClient(app)

    gm_client.post(
        "/v1/api/auth/sign-up/email",
        json={"email": "gm2@ivalice.org", "password": "password123", "name": "GM"},
    )
    player_client.post(
        "/v1/api/auth/sign-up/email",
        json={"email": "mustadio@ivalice.org", "password": "password123", "name": "Mustadio"},
    )
    outsider_client.post(
        "/v1/api/auth/sign-up/email",
        json={"email": "dycedarg@ivalice.org", "password": "password123", "name": "Dycedarg"},
    )

    # 1. Roll attributes endpoint
    roll_res = player_client.post(
        "/v1/api/characters/roll-attributes",
        json={"base_rolls": [2, 6, 10]},
    )
    assert roll_res.status_code == 200
    assert roll_res.json()["scores"] == [8, 17, 12, 13, 16, 9]

    # 2. Options endpoint returns seeded races, classes, skills, technicks, equipage
    opts_res = player_client.get("/v1/api/characters/options")
    assert opts_res.status_code == 200
    opts = opts_res.json()
    assert len(opts["races"]) == 2
    assert len(opts["classes"]) == 2
    assert len(opts["skills"]) == 27
    assert len(opts["technicks"]) == 2
    assert len(opts["equipage"]) == 2

    dwarven = next(r for r in opts["races"] if r["name"] == "Dwarven")
    warrior = next(c for c in opts["classes"] if c["name"] == "Warrior")

    # 3. Calculate character sheet endpoint
    calc_res = player_client.post(
        "/v1/api/characters/calculate",
        json={
            "level": 1,
            "race_id": dwarven["id"],
            "class_id": warrior["id"],
            "attribute_method": "standard_array",
            "base_attributes": {
                "str": 16,
                "vit": 14,
                "agi": 12,
                "int": 10,
                "mnd": 10,
                "chr": 8,
            },
            "trained_skills": ["Acrobatics"],
            "character_technicks": ["Power Attack"],
        },
    )
    assert calc_res.status_code == 200
    sheet = calc_res.json()
    # Dwarven (+2 Vit, -2 Agi) -> Vit 16 (+3), Agi 10 (0)
    assert sheet["attributes"]["vit"] == 16
    assert sheet["attributes"]["agi"] == 10
    # Warrior Base HP 30 + Vit mod (+3) = 33
    assert sheet["stats"]["max_hp"] == 33
    assert sheet["stats"]["init_die"] == "d8"

    # 4. Create private campaign by GM
    camp_res = gm_client.post(
        "/v1/api/campaigns",
        json={"name": "Goug Machine City", "public": False},
    )
    assert camp_res.status_code == 201
    campaign_id = camp_res.json()["campaign_id"]

    # 5. Player creates a built character and assigns it directly to GM's public campaign
    gm_client.patch(
        f"/v1/api/campaigns/{campaign_id}",
        json={"public": True},
    )
    create_char_res = player_client.post(
        "/v1/api/characters",
        json={
            "name": "Balk Fenzor",
            "level": 1,
            "race_id": dwarven["id"],
            "class_id": warrior["id"],
            "campaign_id": campaign_id,
            "data": {
                "attribute_method": "standard_array",
                "base_attributes": {
                    "str": 16,
                    "vit": 14,
                    "agi": 12,
                    "int": 10,
                    "mnd": 10,
                    "chr": 8,
                },
                "trained_skills": ["Acrobatics"],
                "character_technicks": ["Power Attack"],
            },
        },
    )
    assert create_char_res.status_code == 201
    built_char = create_char_res.json()
    char_id = built_char["id"]
    assert built_char["max_hp"] == 33
    assert built_char["init_bonus"] == "d8"
    assert built_char["campaigns"][0]["campaign_id"] == campaign_id

    # Make campaign private again: GM and Player can view the character sheet, Outsider cannot
    gm_client.patch(
        f"/v1/api/campaigns/{campaign_id}",
        json={"public": False},
    )
    gm_view = gm_client.get(f"/v1/api/characters/{char_id}")
    assert gm_view.status_code == 200
    assert gm_view.json()["can_edit"] is False
    assert gm_view.json()["computed"]["stats"]["max_hp"] == 33

    outsider_view = outsider_client.get(f"/v1/api/characters/{char_id}")
    assert outsider_view.status_code == 403

    # Listing characters filtered by campaign_id works for GM and Player
    camp_chars_res = gm_client.get(
        "/v1/api/characters",
        params={"campaign_id": campaign_id},
    )
    assert camp_chars_res.status_code == 200
    assert camp_chars_res.json()["count"] == 1
    assert camp_chars_res.json()["results"][0]["name"] == "Balk Fenzor"


def test_spa_static_cache_control_headers(tmp_path: Path) -> None:
    """SvelteKit immutable assets get 1-year immutable headers; index.html and version.json use no-cache."""

    dist_dir = tmp_path / "dist"
    immutable_dir = dist_dir / "_app" / "immutable" / "chunks"
    immutable_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><title>LastArc</title>")
    (dist_dir / "robots.txt").write_text("User-agent: *\nAllow: /\n")
    (dist_dir / "_app" / "version.json").write_text('{"version":"1"}')
    (immutable_dir / "app.abc123.js").write_text("export default 1;")

    built_app = create_app(frontend_dist_dir=dist_dir)
    client = TestClient(built_app)

    chunk_res = client.get("/_app/immutable/chunks/app.abc123.js")
    assert chunk_res.status_code == 200
    assert chunk_res.headers["cache-control"] == "public, max-age=31536000, immutable"

    version_res = client.get("/_app/version.json")
    assert version_res.status_code == 200
    assert version_res.headers["cache-control"] == "no-cache"

    index_res = client.get("/")
    assert index_res.status_code == 200
    assert index_res.headers["cache-control"] == "no-cache"

    fallback_res = client.get("/compendium")
    assert fallback_res.status_code == 200
    assert fallback_res.headers["cache-control"] == "no-cache"

    robots_res = client.get("/robots.txt")
    assert robots_res.status_code == 200
    assert robots_res.headers["cache-control"] == "public, max-age=3600"


def test_compendium_http_etag_caching_and_book_invalidation() -> None:
    """Read-only rulebook endpoints emit weak ETags, return 304 on match, and invalidate on new books."""

    _seed_sample_db()
    client = TestClient(app)

    # 1. /v1/api/query/schema
    schema_res = client.get("/v1/api/query/schema")
    assert schema_res.status_code == 200
    schema_etag = schema_res.headers["etag"]
    assert schema_etag.startswith('W/"')
    assert "public" in schema_res.headers["cache-control"]
    schema_304 = client.get("/v1/api/query/schema", headers={"If-None-Match": schema_etag})
    assert schema_304.status_code == 304

    # 2. /v1/api/books
    books_res = client.get("/v1/api/books")
    assert books_res.status_code == 200
    books_etag = books_res.headers["etag"]
    assert "stale-while-revalidate" in books_res.headers["cache-control"]
    assert (
        client.get("/v1/api/books", headers={"If-None-Match": books_etag}).status_code
        == 304
    )

    # 3. /v1/api/query
    query_res = client.get("/v1/api/query", params={"type": "monsters", "sort_by": "name"})
    assert query_res.status_code == 200
    query_etag = query_res.headers["etag"]
    assert (
        client.get(
            "/v1/api/query",
            params={"type": "monsters", "sort_by": "name"},
            headers={"If-None-Match": query_etag},
        ).status_code
        == 304
    )

    # 4. /v1/api/compendium/{type}/{id}
    first_monster_id = query_res.json()["results"][0]["id"]
    item_res = client.get(f"/v1/api/compendium/monsters/{first_monster_id}")
    assert item_res.status_code == 200
    item_etag = item_res.headers["etag"]
    assert (
        client.get(
            f"/v1/api/compendium/monsters/{first_monster_id}",
            headers={"If-None-Match": item_etag},
        ).status_code
        == 304
    )

    # 5. /v1/api/characters/options (public when no campaign_id)
    opts_res = client.get("/v1/api/characters/options", params={"sections": "core"})
    assert opts_res.status_code == 200
    opts_etag = opts_res.headers["etag"]
    assert "public" in opts_res.headers["cache-control"]
    assert (
        client.get(
            "/v1/api/characters/options",
            params={"sections": "core"},
            headers={"If-None-Match": opts_etag},
        ).status_code
        == 304
    )

    # Wildcard If-None-Match must never bypass 400/404 validation
    assert (
        client.get(
            "/v1/api/query",
            params={"type": "monsters", "limit": "999"},
            headers={"If-None-Match": "*"},
        ).status_code
        == 400
    )
    assert (
        client.get(
            "/v1/api/compendium/monsters/999999",
            headers={"If-None-Match": "*"},
        ).status_code
        == 404
    )

    # Adding another book must invalidate the catalog fingerprint and produce a new ETag
    populate_database(
        {"monsters": [{"name": "Crystal Dragon", "header": {"cr": "12"}}]},
        source_name="Expansion Bestiary",
    )
    refreshed_books = client.get("/v1/api/books", headers={"If-None-Match": books_etag})
    assert refreshed_books.status_code == 200
    assert refreshed_books.headers["etag"] != books_etag
    assert refreshed_books.json()["count"] == 2


def test_repopulating_existing_book_invalidates_catalog_etag(monkeypatch) -> None:
    """Re-populating an existing book updates Book.last_updated and invalidates ETags; schema version changes also bust ETags."""

    from lastarctoolkit.web.backend.apis import caching

    book = _seed_sample_db()
    client = TestClient(app)

    books_res = client.get("/v1/api/books")
    assert books_res.status_code == 200
    books_etag_v1 = books_res.headers["etag"]
    assert books_res.json()["count"] == 1

    query_res = client.get("/v1/api/query", params={"type": "monsters", "sort_by": "name"})
    assert query_res.status_code == 200
    query_etag_v1 = query_res.headers["etag"]
    goblin = next(m for m in query_res.json()["results"] if m["name"] == "Goblin Scout")

    item_res = client.get(f"/v1/api/compendium/monsters/{goblin['id']}")
    assert item_res.status_code == 200
    item_etag_v1 = item_res.headers["etag"]

    # Confirm 304 before re-import
    assert (
        client.get("/v1/api/books", headers={"If-None-Match": books_etag_v1}).status_code
        == 304
    )

    # Rapidly re-populate the SAME book ("demo.pdf") with updated/new monster entries
    repopulated = populate_database(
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
                        "description": "Updated sneaky cave dweller.",
                    },
                },
                {
                    "name": "Tonberry",
                    "header": {
                        "cr": "6",
                        "size": "Small",
                        "type": "fiend",
                        "alignment": "neutral evil",
                        "level": "6",
                        "description": "Carries a lantern and chef's knife.",
                    },
                },
            ]
        },
        source_name="demo.pdf",
    )
    assert repopulated.uuid == book.uuid

    # Every rulebook endpoint must return 200 with a fresh ETag instead of stale 304
    books_res_v2 = client.get("/v1/api/books", headers={"If-None-Match": books_etag_v1})
    assert books_res_v2.status_code == 200
    assert books_res_v2.json()["count"] == 1
    books_etag_v2 = books_res_v2.headers["etag"]
    assert books_etag_v2 != books_etag_v1

    query_res_v2 = client.get(
        "/v1/api/query",
        params={"type": "monsters", "sort_by": "name"},
        headers={"If-None-Match": query_etag_v1},
    )
    assert query_res_v2.status_code == 200
    assert query_res_v2.headers["etag"] != query_etag_v1
    assert any(m["name"] == "Tonberry" for m in query_res_v2.json()["results"])

    item_res_v2 = client.get(
        f"/v1/api/compendium/monsters/{goblin['id']}",
        headers={"If-None-Match": item_etag_v1},
    )
    assert item_res_v2.status_code == 200
    assert item_res_v2.headers["etag"] != item_etag_v1
    assert (
        item_res_v2.json()["item"]["header"]["description"]
        == "Updated sneaky cave dweller."
    )

    # A second immediate back-to-back re-import must also advance last_updated and ETag
    populate_database(
        {
            "monsters": [
                {
                    "name": "Cactuar",
                    "header": {"cr": "3", "size": "Small", "type": "plant"},
                }
            ]
        },
        source_name="demo.pdf",
    )
    books_res_v3 = client.get("/v1/api/books", headers={"If-None-Match": books_etag_v2})
    assert books_res_v3.status_code == 200
    books_etag_v3 = books_res_v3.headers["etag"]
    assert books_etag_v3 != books_etag_v2

    # Bumping CACHE_SCHEMA_VERSION must invalidate ETags even against an unchanged DB
    etag_before_bump = caching.build_weak_etag("fp", "scope", {"q": "goblin"})
    monkeypatch.setattr(caching, "CACHE_SCHEMA_VERSION", "v999:test")
    etag_after_bump = caching.build_weak_etag("fp", "scope", {"q": "goblin"})
    assert etag_after_bump != etag_before_bump

    books_res_v4 = client.get("/v1/api/books", headers={"If-None-Match": books_etag_v3})
    assert books_res_v4.status_code == 200
    assert books_res_v4.headers["etag"] != books_etag_v3


def test_compendium_item_resolves_digit_prefixed_skills_ids_and_stubs() -> None:
    """Digit-prefixed names like 1-Handed/2-Handed must not hijack Skill IDs 1/2, while numeric IDs, id-slugs, and stubs still resolve."""

    from lastarctoolkit.database import get_session
    from lastarctoolkit.database.models.book_models import Skill

    configure_database("sqlite://")
    book = populate_database(
        {
            "skills": [
                {
                    "name": "Acrobatics",
                    "attribute": "Agi",
                    "trained_only": False,
                    "armour_check_penalty": True,
                    "description": "Keep balance and tumble.",
                },
                {
                    "name": "Athletics",
                    "attribute": "Str",
                    "trained_only": False,
                    "armour_check_penalty": True,
                    "description": "Climb, jump, and swim.",
                },
                {
                    "name": "1-Handed",
                    "attribute": "Str",
                    "trained_only": False,
                    "armour_check_penalty": False,
                    "description": "Attack with one-handed melee weapons.",
                },
                {
                    "name": "2-Handed",
                    "attribute": "Str",
                    "trained_only": False,
                    "armour_check_penalty": False,
                    "description": "Attack with two-handed melee weapons.",
                },
                {
                    "name": "Handed",
                    "attribute": "Str",
                    "trained_only": False,
                    "armour_check_penalty": False,
                    "description": "Hypothetical skill to verify full identifier precedence.",
                },
                {
                    "name": "Lore",
                    "attribute": "Int",
                    "trained_only": True,
                    "armour_check_penalty": False,
                    "description": "Recall specialized knowledge.",
                },
            ],
            "equipage": [
                {
                    "name": "10 Foot Pole",
                    "category": "Adventuring Gear",
                    "cost": "20",
                    "availability": "Common",
                    "description": "A wooden pole for probing traps.",
                }
            ],
        },
        source_name="Core Rulebook",
    )

    with get_session() as session:
        lore_stub = Skill(source_id=book.uuid, name="Lore (terrestrial)")
        orphan_stub = Skill(source_id=book.uuid, name="Orphan Stub Skill")
        session.add_all([lore_stub, orphan_stub])
        session.commit()
        lore_stub_id = lore_stub.id
        orphan_stub_id = orphan_stub.id

        skills_by_name = {
            s.name: s.id for s in session.query(Skill).all()
        }

    assert skills_by_name["Acrobatics"] == 1
    assert skills_by_name["Athletics"] == 2
    one_handed_id = skills_by_name["1-Handed"]
    two_handed_id = skills_by_name["2-Handed"]

    client = TestClient(app)

    # Digit-prefixed skills must resolve to 1-Handed / 2-Handed, NOT IDs 1 / 2 or "Handed"
    for slug, expected_name in (
        ("1-handed", "1-Handed"),
        ("1-Handed", "1-Handed"),
        ("2-handed", "2-Handed"),
        ("2-Handed", "2-Handed"),
        (f"{one_handed_id}-1-handed", "1-Handed"),
        (f"{two_handed_id}-2-handed", "2-Handed"),
        ("999-1-handed", "1-Handed"),
    ):
        res = client.get(f"/v1/api/compendium/skills/{slug}")
        assert res.status_code == 200, f"Failed for {slug}"
        assert res.json()["item"]["name"] == expected_name

    # Numeric-only IDs and matching {id}-{slug} still resolve directly
    assert client.get("/v1/api/compendium/skills/1").json()["item"]["name"] == "Acrobatics"
    assert client.get("/v1/api/compendium/skills/2").json()["item"]["name"] == "Athletics"
    assert (
        client.get("/v1/api/compendium/skills/1-acrobatics").json()["item"]["name"]
        == "Acrobatics"
    )
    assert (
        client.get(f"/v1/api/compendium/skills/{one_handed_id}").json()["item"]["name"]
        == "1-Handed"
    )

    # Stale/mismatched {id}-{slug} falls back to slug instead of hijacking the ID's record
    assert (
        client.get("/v1/api/compendium/skills/2-acrobatics").json()["item"]["name"]
        == "Acrobatics"
    )
    assert (
        client.get("/v1/api/compendium/skills/999-acrobatics").json()["item"]["name"]
        == "Acrobatics"
    )
    assert client.get("/v1/api/compendium/skills/1-nonexistent").status_code == 404

    # Stub IDs resolve to canonical non-stub when available, or return the stub as last resort
    assert (
        client.get(f"/v1/api/compendium/skills/{lore_stub_id}").json()["item"]["name"]
        == "Lore"
    )
    assert (
        client.get(
            f"/v1/api/compendium/skills/{lore_stub_id}-lore-terrestrial"
        ).json()["item"]["name"]
        == "Lore"
    )
    assert (
        client.get(f"/v1/api/compendium/skills/{orphan_stub_id}").json()["item"]["name"]
        == "Orphan Stub Skill"
    )

    # Digit-prefixed name with spaces works even when the numeric prefix ID does not exist
    pole_res = client.get("/v1/api/compendium/equipage/10-foot-pole")
    assert pole_res.status_code == 200
    assert pole_res.json()["item"]["name"] == "10 Foot Pole"


def test_campaign_scoped_character_options_are_private_no_cache() -> None:
    """GET /v1/api/characters/options with campaign_id must never emit public cache headers."""

    _seed_sample_db()
    client = TestClient(app)

    sign_up = client.post(
        "/v1/api/auth/sign-up/email",
        json={
            "email": "cache-gm@example.com",
            "password": "securepassword123",
            "name": "Cache GM",
        },
    )
    assert sign_up.status_code == 201

    camp_res = client.post(
        "/v1/api/campaigns",
        json={"name": "Private Campaign", "public": False},
    )
    assert camp_res.status_code == 201
    campaign_id = camp_res.json()["campaign_id"]

    opts_res = client.get(
        "/v1/api/characters/options",
        params={"campaign_id": campaign_id, "sections": "core"},
    )
    assert opts_res.status_code == 200
    assert opts_res.headers["cache-control"] == "private, no-cache"
    assert "etag" not in opts_res.headers



