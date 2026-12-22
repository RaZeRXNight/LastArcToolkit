"""Tests for the SQLAlchemy monster schema."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models.base import Base
from lastarctoolkit.database.models.book_models import (
    Ability,
    BaseClass,
    Behavior,
    Book,
    ClassLevelPerk,
    ClassSkill,
    ClassTalent,
    ClassTalentTree,
    ClassTechnick,
    Equipage,
    HighArcana,
    Magick,
    MagickDCEffect,
    MagickEquipage,
    MagickSchool,
    Monster,
    MonsterSkill,
    Performance,
    PerformanceDCEffect,
    Race,
    RacialTrait,
    Skill,
    SkillAction,
    Technick,
)
from lastarctoolkit.database.models.web_models import (
    AuthAccount,
    AuthSession,
    AuthVerification,
    Campaign,
    CampaignCharacter,
    CampaignEncounter,
    CampaignSource,
    Character,
    Encounter,
    EncounterMonster,
    EncounterState,
    User,
)


def test_monster_related_records_round_trip() -> None:
    """Abilities, technicks, and skills belong to their monster."""

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    source = Book(name="Last Arc, first edition")
    monster = Monster(
        source=source,
        name="Owlbear",
        challenge_rating="4",
        attributes={"str": "+5"},
        abilities=[
            Ability(
                source=source,
                name="Rend",
                description="A vicious follow-up attack.",
            )
        ],
        technicks=[Technick(source=source, name="Power Attack")],
        skill_links=[
            MonsterSkill(
                source=source,
                skill=Skill(source=source, name="perception"),
                modifier="+8",
            )
        ],
    )

    with Session(engine) as session:
        session.add(monster)
        session.commit()

        stored = session.scalar(select(Monster).where(Monster.name == "Owlbear"))
        assert stored is not None
        assert stored.challenge_rating == "4"
        assert stored.attributes == {"str": "+5"}
        assert [ability.name for ability in stored.abilities] == ["Rend"]
        assert [technick.name for technick in stored.technicks] == ["Power Attack"]
        assert [(link.skill.name, link.modifier) for link in stored.skill_links] == [
            ("perception", "+8")
        ]


def test_entries_with_the_same_name_can_belong_to_different_sources() -> None:
    """Names are unique within a PDF source, rather than across all PDFs."""

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    first_edition = Book(name="Last Arc, first edition")
    revised_edition = Book(name="Last Arc, revised edition")

    with Session(engine) as session:
        session.add_all(
            [
                first_edition,
                revised_edition,
                Monster(source=first_edition, name="Owlbear"),
                Monster(source=revised_edition, name="Owlbear"),
            ]
        )
        session.commit()

        stored = session.scalars(
            select(Monster).where(Monster.name == "Owlbear")
        ).all()
        assert len(stored) == 2
        assert {monster.source.name for monster in stored} == {
            "Last Arc, first edition",
            "Last Arc, revised edition",
        }


def test_full_database_schema_round_trip() -> None:
    """Races, classes, skills, technicks, magick, performances, and equipage persist."""

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    source = Book(name="Last Arc Core Rulebook")
    acrobatics = Skill(
        source=source,
        name="Acrobatics",
        attribute="Agi",
        trained_only=False,
        armour_check_penalty=True,
        description="Maintain balance and tumble.",
        additional="Special notes.",
        time="Move action.",
        retry="No.",
        actions=[
            SkillAction(
                name="Balance",
                trained_only=False,
                description="Move across a narrow surface.",
                sort_order=0,
            ),
            SkillAction(
                name="Tumble",
                trained_only=True,
                description="Move through threatened squares.",
                sort_order=1,
            ),
        ],
    )
    power_attack = Technick(
        source=source,
        name="Power Attack",
        description="Trade accuracy for damage.",
        prerequisites=["Str 13"],
        special="Can be used with two-handed weapons.",
    )
    cleave = Technick(
        source=source,
        name="Cleave",
        description="Strike an adjacent foe.",
        prerequisites=["Power Attack"],
    )
    dwarf = Race(
        source=source,
        name="Dwarven",
        metadata={"attribute_adjustments": "+2 Vit, -2 Agi"},
        traits=[
            RacialTrait(
                name="Hardy",
                description="Resilient against toxins.",
                sort_order=0,
            ),
            RacialTrait(
                name="Known Languages",
                description="Common, Dwarven.",
                sort_order=1,
            ),
        ],
        technicks=[power_attack],
    )
    warrior = BaseClass(
        source=source,
        name="Warrior",
        description="A frontline combatant.",
        hit_points="12 + Vit at 1st level.",
        mana_points="2 + Wil at 1st level.",
        defence_bonuses="+2 Fortitude.",
        initiative="1d6.",
        starting_gold="150 gold pieces.",
        level_perks=[
            ClassLevelPerk(level=1, features=["Talent", "Bonus Technick"]),
            ClassLevelPerk(level=2, features=["Talent"]),
        ],
        class_skills=[
            ClassSkill(skill=acrobatics, trained="4 + Int modifier skills")
        ],
        talent_trees=[
            ClassTalentTree(
                name="Juggernaut",
                description="Unstoppable force.",
                sort_order=0,
                talents=[
                    ClassTalent(
                        name="Unyielding",
                        description="Gain DR 2/-.",
                        prerequisites=["Vit 15"],
                        sort_order=0,
                    )
                ],
            )
        ],
        class_technicks=[
            ClassTechnick(
                technick=power_attack, grant_type="starting", sort_order=0
            ),
            ClassTechnick(technick=cleave, grant_type="bonus", sort_order=0),
        ],
    )
    pyromancy = MagickSchool(
        source=source,
        name="Pyromancy",
        description="The art of fire magick.",
    )
    fireball = Magick(
        source=source,
        school=pyromancy,
        name="Fireball",
        mp_cost=3,
        description="Hurl a fiery orb.",
        time="Standard Action",
        target="Area 3x3.",
        check="Make a Magick check.",
        special="Ignites combustibles.",
        dc_effects=[
            MagickDCEffect(dc=15, description="2d6 fire damage.", sort_order=0),
            MagickDCEffect(dc=20, description="4d6 fire damage.", sort_order=1),
        ],
    )
    arcana = HighArcana(
        source=source,
        name="Meteor Swarm",
        description="Call down blazing meteors.",
    )
    ballad = Performance(
        source=source,
        name="Ballad of Courage",
        description="Bolster allies' resolve.",
        check="Make a Perform check.",
        special="Lasts while maintained.",
        dc_effects=[
            PerformanceDCEffect(
                dc=15, description="+1 morale bonus.", sort_order=0
            )
        ],
    )
    staff = Equipage(
        source=source,
        name="Flame Staff",
        category="weapons",
        cost="500",
        availability="Rare",
        description="A staff wreathed in embers.",
        crafting="Smithing: DC 20",
        cursed_item=None,
        bulk="Takes up 1 bulk",
        properties={"damage": "1d6", "size": "Medium"},
        magick_links=[
            MagickEquipage(
                magick=fireball,
                relationship_type="grants",
                description="Allows casting Fireball.",
            )
        ],
    )
    dragon = Monster(
        source=source,
        name="Red Dragon",
        behaviors=[
            Behavior(
                source=source,
                name="Aggressive",
                description="Attacks the nearest threat.",
            )
        ],
        magicks=[fireball],
        performances=[ballad],
    )

    with Session(engine) as session:
        session.add_all([dwarf, warrior, arcana, staff, dragon])
        session.commit()

        stored_race = session.scalar(select(Race).where(Race.name == "Dwarven"))
        assert stored_race is not None
        assert stored_race.race_metadata == {
            "attribute_adjustments": "+2 Vit, -2 Agi"
        }
        assert [t.name for t in stored_race.traits] == [
            "Hardy",
            "Known Languages",
        ]
        assert [t.name for t in stored_race.technicks] == ["Power Attack"]

        stored_class = session.scalar(
            select(BaseClass).where(BaseClass.name == "Warrior")
        )
        assert stored_class is not None
        assert [(p.level, p.features) for p in stored_class.level_perks] == [
            (1, ["Talent", "Bonus Technick"]),
            (2, ["Talent"]),
        ]
        assert [s.name for s in stored_class.skills] == ["Acrobatics"]
        assert stored_class.class_skills[0].trained == "4 + Int modifier skills"
        assert (
            stored_class.talent_trees[0].talents[0].prerequisites == ["Vit 15"]
        )
        assert [
            (ct.technick.name, ct.grant_type)
            for ct in stored_class.class_technicks
        ] == [
            ("Power Attack", "starting"),
            ("Cleave", "bonus"),
        ]

        stored_magick = session.scalar(
            select(Magick).where(Magick.name == "Fireball")
        )
        assert stored_magick is not None
        assert stored_magick.school is not None
        assert stored_magick.school.name == "Pyromancy"
        assert [(e.dc, e.description) for e in stored_magick.dc_effects] == [
            (15, "2d6 fire damage."),
            (20, "4d6 fire damage."),
        ]

        stored_item = session.scalar(
            select(Equipage).where(Equipage.name == "Flame Staff")
        )
        assert stored_item is not None
        assert stored_item.properties == {"damage": "1d6", "size": "Medium"}
        assert [m.name for m in stored_item.magicks] == ["Fireball"]
        assert stored_item.magick_links[0].relationship_type == "grants"

        stored_monster = session.scalar(
            select(Monster).where(Monster.name == "Red Dragon")
        )
        assert stored_monster is not None
        assert [b.name for b in stored_monster.behaviors] == ["Aggressive"]
        assert [m.name for m in stored_monster.magicks] == ["Fireball"]
        assert [p.name for p in stored_monster.performances] == [
            "Ballad of Courage"
        ]
        assert (
            stored_monster.performances[0].dc_effects[0].description
            == "+1 morale bonus."
        )


def test_monster_queries_create_and_read_from_parser_output() -> None:
    """create_monster, create_monsters, and read helpers persist parsed monster dicts."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query.monster import (
        create_monster,
        get_monster_by_id,
        get_monster_by_name,
        get_monsters,
        monster_to_dict,
    )

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    parsed_monster = {
        "name": "Owlbear",
        "header": {
            "cr": "4",
            "xp": "1,200",
            "hp": "52",
            "mp": "10",
            "init": "+5",
            "speed": "30 ft.",
            "senses": "darkvision 60 ft.",
            "alignment": "neutral",
            "size": "Large",
            "type": "magical beast",
            "level": "5",
            "behavior": "Aggressive, Territorial",
            "description": "A ferocious feathered beast.",
        },
        "defence": {
            "ref": "+4",
            "fort": "+8",
            "will": "+3",
            "dr": "5/slashing",
            "immunity": ["fear"],
            "weakness": ["fire"],
            "sr": "15",
        },
        "offence": {
            "attacks": [
                {
                    "type": "Melee",
                    "name": "bite",
                    "bonus": "+9",
                    "damage": "1d8+5",
                }
            ],
            "space": "10 ft.",
            "reach": "5 ft.",
        },
        "statistics": {
            "attributes": {"str": "+5", "vit": "+4"},
            "technicks": ["Power Attack"],
            "skills": {"perception": "+8"},
        },
        "abilities": [
            {"name": "Rend", "description": "Deals extra damage on two hits."}
        ],
    }

    book = populate_database(
        {"monsters": [parsed_monster]},
        source_name="Last Arc Demo PDF",
    )

    with get_session() as session:
        all_monsters = get_monsters(session, source_id=book.uuid)
        assert len(all_monsters) == 1

        by_name = get_monster_by_name(
            session, "Owlbear", source_id=book.uuid
        )
        assert by_name is not None
        assert by_name.challenge_rating == "4"
        assert by_name.immunities == ["fear"]
        assert by_name.weaknesses == ["fire"]
        assert by_name.defence_data == {"sr": "15"}
        assert [b.name for b in by_name.behaviors] == [
            "Aggressive",
            "Territorial",
        ]
        assert [a.name for a in by_name.abilities] == ["Rend"]
        assert [t.name for t in by_name.technicks] == ["Power Attack"]
        assert [(s.skill.name, s.modifier) for s in by_name.skill_links] == [
            ("perception", "+8")
        ]

        by_id = get_monster_by_id(session, by_name.id)
        assert by_id is not None
        assert by_id.name == "Owlbear"
        assert monster_to_dict(by_id) == parsed_monster

        updated = create_monster(
            session,
            book.uuid,
            {"name": "Owlbear", "header": {"cr": "5"}},
        )
        session.commit()
        assert updated.id == by_name.id
        assert updated.challenge_rating == "5"


def test_all_entity_queries_and_populate_database() -> None:
    """populate_database and entity query modules persist and retrieve every category."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query import (
        get_class_by_id,
        get_class_by_name,
        get_classes,
        get_equipage,
        get_equipage_by_id,
        get_equipage_by_name,
        get_high_arcana,
        get_magick_by_id,
        get_magick_by_name,
        get_magick_schools,
        get_magicks,
        get_monster_by_name,
        get_performance_by_id,
        get_performance_by_name,
        get_performances,
        get_race_by_id,
        get_race_by_name,
        get_races,
        get_skill_by_id,
        get_skill_by_name,
        get_skills,
        get_technick_by_id,
        get_technick_by_name,
        get_technicks,
    )

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    parsed_payload = {
        "races": [
            {
                "name": "Dwarven",
                "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
                "traits": [
                    {"name": "Hardy", "description": "+1 to all defences."},
                    {
                        "name": "Known Languages",
                        "description": "Dwarven and Common.",
                    },
                ],
                "technicks": ["Power Attack"],
            }
        ],
        "classes": [
            {
                "name": "Bard",
                "description": "Support allies through song.",
                "progression": [
                    {
                        "level": 1,
                        "features": ["Defence Bonuses", "Starting Technicks"],
                    }
                ],
                "class_skills": {
                    "trained": "6+Int modifier",
                    "skills": ["Acrobatics"],
                },
                "hit_points": "24+Vit modifier.",
                "mana_points": "6+Mnd modifier.",
                "defence_bonuses": "+2 Ref and +1 Will.",
                "initiative": "1d6.",
                "starting_technicks": ["Bardic Study"],
                "talent_trees": [
                    {
                        "name": "Academic",
                        "description": "Learned scholars.",
                        "talents": [
                            {
                                "name": "Educated",
                                "description": "Roll Lore untrained.",
                                "prerequisites": ["Int 13"],
                            }
                        ],
                    }
                ],
                "bonus_technicks": ["Power Attack"],
                "starting_gold": "750 gold pieces.",
            }
        ],
        "skills": [
            {
                "name": "Acrobatics",
                "attribute": "Agi",
                "trained_only": False,
                "armour_check_penalty": True,
                "classes": ["Bard"],
                "description": "Keep balance and tumble.",
                "actions": [
                    {
                        "name": "Balance",
                        "trained_only": False,
                        "description": "Cross narrow surfaces.",
                    }
                ],
                "additional": "Cannot Take 10.",
                "time": "Part of movement.",
                "retry": "None",
            }
        ],
        "technicks": [
            {
                "name": "Power Attack",
                "description": "Trade accuracy for melee damage.",
                "prerequisites": ["Strength 13"],
                "special": "Doubled with two-handed weapons.",
            }
        ],
        "magick": {
            "schools": [
                {
                    "name": "Green Magick",
                    "description": "Terrestrial magick.",
                }
            ],
            "spells": [
                {
                    "name": "Boulder",
                    "school": "Green Magick",
                    "mp_cost": 6,
                    "description": "Hurl a boulder.",
                    "time": "Primary Action",
                    "target": "One creature within 6 squares.",
                    "check": "Make a Spellcraft check.",
                    "dc_effects": [
                        {"dc": 15, "description": "2d6 blunt damage."}
                    ],
                    "special": "Stuns on secondary effect.",
                }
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
                "name": "Savage Scherzo",
                "description": "A blustering tune.",
                "check": "Make a Perform check.",
                "dc_effects": [
                    {"dc": 20, "description": "1d4 unaspected damage."}
                ],
                "special": "Mind effect.",
            }
        ],
        "equipage": [
            {
                "name": "Battleaxe",
                "category": "Axes",
                "cost": "400",
                "attack_bonus": "-",
                "damage": "2d8",
                "damage_type": "Slashing",
                "size": "Medium",
                "availability": "Common",
                "description": "A versatile war axe.",
                "crafting": "Smithing: DC 15",
                "magicks": ["Boulder"],
            }
        ],
        "monsters": [
            {
                "name": "Goblin Chanter",
                "header": {"cr": "1"},
                "statistics": {
                    "skills": {"acrobatics": "+6"},
                    "technicks": ["Power Attack"],
                    "magicks": ["Boulder"],
                    "performances": ["Savage Scherzo"],
                },
            }
        ],
    }

    book = populate_database(parsed_payload, source_name="Demo Source")

    with get_session() as session:
        race = get_race_by_name(session, "dwarven", source_id=book.uuid)
        assert race is not None
        assert get_race_by_id(session, race.id) == race
        assert len(get_races(session, source_id=book.uuid)) == 1
        assert [t.name for t in race.traits] == ["Hardy", "Known Languages"]

        bard = get_class_by_name(session, "bard", source_id=book.uuid)
        assert bard is not None
        assert get_class_by_id(session, bard.id) == bard
        assert len(get_classes(session, source_id=book.uuid)) == 1
        assert bard.level_perks[0].features == [
            "Defence Bonuses",
            "Starting Technicks",
        ]
        assert bard.talent_trees[0].talents[0].name == "Educated"

        skill = get_skill_by_name(session, "acrobatics", source_id=book.uuid)
        assert skill is not None
        assert get_skill_by_id(session, skill.id) == skill
        assert len(get_skills(session, source_id=book.uuid)) == 1
        assert [a.name for a in skill.actions] == ["Balance"]

        tech = get_technick_by_name(
            session, "power attack", source_id=book.uuid
        )
        assert tech is not None
        assert get_technick_by_id(session, tech.id) == tech
        assert len(get_technicks(session, source_id=book.uuid)) == 1
        assert len(get_technicks(session, source_id=book.uuid, include_stubs=True)) == 2
        assert tech.prerequisites == ["Strength 13"]

        spell = get_magick_by_name(session, "boulder", source_id=book.uuid)
        assert spell is not None
        assert get_magick_by_id(session, spell.id) == spell
        assert len(get_magicks(session, source_id=book.uuid)) == 1
        assert len(get_magick_schools(session, source_id=book.uuid)) == 1
        assert len(get_high_arcana(session, source_id=book.uuid)) == 1
        assert spell.dc_effects[0].dc == 15

        perf = get_performance_by_name(
            session, "savage scherzo", source_id=book.uuid
        )
        assert perf is not None
        assert get_performance_by_id(session, perf.id) == perf
        assert len(get_performances(session, source_id=book.uuid)) == 1
        assert perf.dc_effects[0].dc == 20

        axe = get_equipage_by_name(
            session, "battleaxe", source_id=book.uuid, category="Axes"
        )
        assert axe is not None
        assert get_equipage_by_id(session, axe.id) == axe
        assert len(get_equipage(session, source_id=book.uuid)) == 1
        assert axe.properties == {
            "attack_bonus": "-",
            "damage": "2d8",
            "damage_type": "Slashing",
            "size": "Medium",
        }
        assert [m.name for m in axe.magicks] == ["Boulder"]

        goblin = get_monster_by_name(
            session, "goblin chanter", source_id=book.uuid
        )
        assert goblin is not None
        assert goblin.skill_links[0].skill.id == skill.id
        assert [m.name for m in goblin.magicks] == ["Boulder"]
        assert [p.name for p in goblin.performances] == ["Savage Scherzo"]


def test_get_monsters_filtering_sorting_and_pagination() -> None:
    """get_monsters supports querying, field filters, sorting, and pagination."""

    import pytest

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query.monster import get_monsters

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    monsters_payload = [
        {
            "name": "Goblin Scout",
            "header": {
                "cr": "1/2",
                "xp": "200",
                "hp": "12",
                "mp": "0",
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
                "xp": "1,200",
                "hp": "52",
                "mp": "10",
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
                "xp": "1,200",
                "hp": "40",
                "mp": "5",
                "size": "Medium",
                "type": "undead",
                "alignment": "lawful evil",
                "level": "4",
                "description": "An armoured skeletal warrior.",
            },
        },
    ]

    populate_database({"monsters": monsters_payload}, source_name="Demo Source")

    with get_session() as session:
        # Query substring search (matches name, type, or description)
        assert [m.name for m in get_monsters(session, query="feathered")] == [
            "Owlbear"
        ]
        assert [m.name for m in get_monsters(session, query="UNDEAD")] == [
            "Skeleton Knight"
        ]
        assert [m.name for m in get_monsters(session, query="goblin")] == [
            "Goblin Scout"
        ]

        # Specific field filters
        assert [m.name for m in get_monsters(session, name="knight")] == [
            "Skeleton Knight"
        ]
        assert [m.name for m in get_monsters(session, cr="4")] == [
            "Owlbear",
            "Skeleton Knight",
        ]
        assert [
            m.name for m in get_monsters(session, monster_type="beast")
        ] == ["Owlbear"]
        assert [m.name for m in get_monsters(session, size="small")] == [
            "Goblin Scout"
        ]
        assert [m.name for m in get_monsters(session, alignment="evil")] == [
            "Goblin Scout",
            "Skeleton Knight",
        ]
        assert [m.name for m in get_monsters(session, level="5")] == [
            "Owlbear"
        ]

        # Combined filters
        assert [
            m.name for m in get_monsters(session, cr="4", size="Medium")
        ] == ["Skeleton Knight"]

        # Sorting
        assert [
            m.name
            for m in get_monsters(
                session, sort_by="name", sort_order="desc"
            )
        ] == ["Skeleton Knight", "Owlbear", "Goblin Scout"]
        assert [
            m.name
            for m in get_monsters(
                session, sort_by="level", sort_order="asc"
            )
        ] == ["Goblin Scout", "Skeleton Knight", "Owlbear"]

        # Pagination
        assert [m.name for m in get_monsters(session, limit=2)] == [
            "Goblin Scout",
            "Owlbear",
        ]
        assert [
            m.name for m in get_monsters(session, limit=1, offset=1)
        ] == ["Owlbear"]
        assert [m.name for m in get_monsters(session, offset=2)] == [
            "Skeleton Knight"
        ]

        # Validation errors
        with pytest.raises(ValueError, match="Unsupported sort_by"):
            get_monsters(session, sort_by="invalid_column")
        with pytest.raises(ValueError, match="Unsupported sort_order"):
            get_monsters(session, sort_order="sideways")
        with pytest.raises(ValueError, match="limit must be between 1 and 15"):
            get_monsters(session, limit=-1)
        with pytest.raises(ValueError, match="limit must be between 1 and 15"):
            get_monsters(session, limit=0)
        with pytest.raises(ValueError, match="limit must be between 1 and 15"):
            get_monsters(session, limit=16)
        with pytest.raises(ValueError, match="offset must be >= 0"):
            get_monsters(session, offset=-1)

        # Forced default pagination limit (DEFAULT_QUERY_LIMIT = 10)
        populate_database(
            {
                "monsters": [
                    {"name": f"Extra Monster {idx:02d}"} for idx in range(15)
                ]
            },
            source_name="Extra Source",
        )
        default_page = get_monsters(session)
        assert len(default_page) == 10
        max_page = get_monsters(session, limit=15)
        assert len(max_page) == 15


def test_race_class_skill_technick_serializers_and_filters() -> None:
    """race_to_dict, class_to_dict, skill_to_dict, and technick_to_dict round-trip parsed records."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query import (
        class_to_dict,
        get_classes,
        get_races,
        get_skills,
        get_technicks,
        race_to_dict,
        skill_to_dict,
        technick_to_dict,
    )

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    race_data = {
        "name": "Dwarven",
        "metadata": {"attribute_adjustments": "+2 Vit, -2 Agi"},
        "traits": [
            {"name": "Hardy", "description": "+1 to all defences."},
        ],
        "technicks": ["Power Attack"],
    }
    class_data = {
        "name": "Bard",
        "description": "Support allies through song.",
        "progression": [
            {"level": 1, "features": ["Defence Bonuses", "Starting Technicks"]}
        ],
        "class_skills": {
            "trained": "6+Int modifier",
            "skills": ["Acrobatics"],
        },
        "hit_points": "24+Vit modifier.",
        "mana_points": "6+Mnd modifier.",
        "defence_bonuses": "+2 Ref and +1 Will.",
        "initiative": "1d6.",
        "starting_technicks": ["Bardic Study"],
        "talent_trees": [
            {
                "name": "Academic",
                "description": "Learned scholars.",
                "talents": [
                    {
                        "name": "Educated",
                        "description": "Roll Lore untrained.",
                        "prerequisites": ["Int 13"],
                    }
                ],
            }
        ],
        "bonus_technicks": ["Power Attack"],
        "starting_gold": "750 gold pieces.",
    }
    skill_data = {
        "name": "Acrobatics",
        "attribute": "Agi",
        "trained_only": False,
        "armour_check_penalty": True,
        "classes": ["Bard"],
        "description": "Keep balance and tumble.",
        "actions": [
            {
                "name": "Balance",
                "trained_only": False,
                "description": "Cross narrow surfaces.",
            }
        ],
        "additional": "Cannot Take 10.",
        "time": "Part of movement.",
        "retry": "None",
    }
    technick_data = {
        "name": "Power Attack",
        "description": "Trade accuracy for melee damage.",
        "prerequisites": ["Strength 13"],
        "special": "Doubled with two-handed weapons.",
    }

    populate_database(
        {
            "races": [race_data],
            "classes": [class_data],
            "skills": [skill_data],
            "technicks": [technick_data],
        },
        source_name="Demo Source",
    )

    with get_session() as session:
        races = get_races(session, name="dwar")
        assert len(races) == 1
        assert race_to_dict(races[0]) == race_data

        classes = get_classes(session, query="song")
        assert len(classes) == 1
        assert class_to_dict(classes[0]) == class_data

        skills = get_skills(
            session,
            attribute="agi",
            trained_only=False,
            armour_check_penalty=True,
        )
        assert len(skills) == 1
        assert skill_to_dict(skills[0]) == skill_data

        technicks = get_technicks(session, query="melee")
        assert len(technicks) == 1
        assert technick_to_dict(technicks[0]) == technick_data


def test_equipage_magick_performance_serializers_and_filters() -> None:
    """equipage_to_dict, magick_to_dict, magick_school_to_dict, high_arcana_to_dict, and performance_to_dict round-trip parsed records."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query import (
        equipage_to_dict,
        get_equipage,
        get_high_arcana,
        get_magick_schools,
        get_magicks,
        get_performances,
        high_arcana_to_dict,
        magick_school_to_dict,
        magick_to_dict,
        performance_to_dict,
    )

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    equipage_data = {
        "name": "Battleaxe",
        "category": "Axes",
        "cost": "400",
        "attack_bonus": "-",
        "damage": "2d8",
        "damage_type": "Slashing",
        "size": "Medium",
        "availability": "Common",
        "description": "A versatile war axe.",
        "crafting": "Smithing: DC 15",
    }
    school_data = {
        "name": "Green Magick",
        "description": "Terrestrial magick.",
    }
    spell_data = {
        "name": "Boulder",
        "school": "Green Magick",
        "mp_cost": 6,
        "description": "Hurl a boulder.",
        "time": "Primary Action",
        "target": "One creature within 6 squares.",
        "check": "Make a Spellcraft check.",
        "dc_effects": [{"dc": 15, "description": "2d6 blunt damage."}],
        "special": "Stuns on secondary effect.",
    }
    arcana_data = {
        "name": "Adamant Spell",
        "description": "Ignore Break Gauge penalties.",
    }
    perf_data = {
        "name": "Savage Scherzo",
        "description": "A blustering tune.",
        "check": "Make a Perform check.",
        "dc_effects": [{"dc": 20, "description": "1d4 unaspected damage."}],
        "special": "Mind effect.",
    }

    populate_database(
        {
            "equipage": [equipage_data],
            "magick": {
                "schools": [school_data],
                "spells": [spell_data],
                "high_arcana": [arcana_data],
            },
            "performances": [perf_data],
        },
        source_name="Demo Source",
    )

    with get_session() as session:
        items = get_equipage(
            session, category="axes", availability="common", cost="400"
        )
        assert len(items) == 1
        assert equipage_to_dict(items[0]) == equipage_data

        schools = get_magick_schools(session, query="terrestrial")
        assert len(schools) == 1
        assert magick_school_to_dict(schools[0]) == school_data

        spells = get_magicks(session, school="green", mp_cost=6)
        assert len(spells) == 1
        assert magick_to_dict(spells[0]) == spell_data

        arcana = get_high_arcana(session, name="adamant")
        assert len(arcana) == 1
        assert high_arcana_to_dict(arcana[0]) == arcana_data

        perfs = get_performances(session, query="blustering")
        assert len(perfs) == 1
        assert performance_to_dict(perfs[0]) == perf_data


def test_reference_stubs_from_monsters_are_hidden_from_compendium_and_builder_queries() -> None:
    """Monster/class FK reference stubs stay linked on monsters but are excluded from default catalog queries."""

    from lastarctoolkit.database import (
        configure_database,
        get_session,
        init_db,
        populate_database,
    )
    from lastarctoolkit.database.query import (
        get_character_builder_options,
        get_magicks,
        get_monster_by_name,
        get_performances,
        get_skills,
        get_technicks,
    )

    test_engine = configure_database("sqlite://")
    init_db(test_engine)

    book = populate_database(
        {
            "technicks": [
                {
                    "name": "Burnout",
                    "description": "Move twice your base speed.",
                    "prerequisites": ["Trained in Athletics"],
                    "special": "",
                }
            ],
            "monsters": [
                {
                    "name": "Goblin Trapper",
                    "header": {"cr": "5"},
                    "offence": {
                        "spells": ["Cleanse"],
                        "performances": ["Knight's Paeon"],
                    },
                    "statistics": {
                        "technicks": ["Precise Shot", "Burnout"],
                        "skills": {"perception": "+10"},
                    },
                }
            ],
        },
        source_name="Supplement Book",
    )

    with get_session() as session:
        monster = get_monster_by_name(session, "Goblin Trapper", source_id=book.uuid)
        assert monster is not None
        assert {t.name for t in monster.technicks} == {"Precise Shot", "Burnout"}
        assert [s.skill.name for s in monster.skill_links] == ["perception"]
        assert [m.name for m in monster.magicks] == ["Cleanse"]
        assert [p.name for p in monster.performances] == ["Knight's Paeon"]

        # Default compendium queries exclude descriptionless FK stubs
        assert [t.name for t in get_technicks(session, source_id=book.uuid)] == ["Burnout"]
        assert get_skills(session, source_id=book.uuid) == []
        assert get_magicks(session, source_id=book.uuid) == []
        assert get_performances(session, source_id=book.uuid) == []

        # include_stubs=True still exposes placeholder rows if explicitly requested
        assert len(get_technicks(session, source_id=book.uuid, include_stubs=True)) == 2
        assert len(get_skills(session, source_id=book.uuid, include_stubs=True)) == 1
        assert len(get_magicks(session, source_id=book.uuid, include_stubs=True)) == 1
        assert len(get_performances(session, source_id=book.uuid, include_stubs=True)) == 1

        # Character builder options also exclude performance stubs
        options = get_character_builder_options(session, source_ids=[book.uuid])
        assert [t["name"] for t in options["technicks"]] == ["Burnout"]
        assert options["magick"] == []
        assert options["performances"] == []


def test_postgres_engine_uses_queue_pool_configuration() -> None:
    """PostgreSQL URLs configure SQLAlchemy QueuePool with pooling settings."""

    from sqlalchemy.pool import QueuePool, StaticPool

    from lastarctoolkit.database import (
        DEFAULT_MAX_OVERFLOW,
        DEFAULT_POOL_PRE_PING,
        DEFAULT_POOL_RECYCLE,
        DEFAULT_POOL_SIZE,
        DEFAULT_POOL_TIMEOUT,
        DEFAULT_POOL_USE_LIFO,
        _build_engine,
    )

    pg_engine = _build_engine(
        "postgresql://postgres:password@localhost:5432/postgres"
    )
    assert isinstance(pg_engine.pool, QueuePool)
    assert pg_engine.pool.size() == DEFAULT_POOL_SIZE
    assert pg_engine.pool._max_overflow == DEFAULT_MAX_OVERFLOW
    assert pg_engine.pool._timeout == DEFAULT_POOL_TIMEOUT
    assert pg_engine.pool._recycle == DEFAULT_POOL_RECYCLE
    assert pg_engine.pool._pre_ping is DEFAULT_POOL_PRE_PING
    assert pg_engine.pool._pool.use_lifo is DEFAULT_POOL_USE_LIFO

    custom_pg_engine = _build_engine(
        "postgresql://postgres:password@localhost:5432/postgres",
        pool_size=20,
        max_overflow=0,
        pool_use_lifo=True,
    )
    assert isinstance(custom_pg_engine.pool, QueuePool)
    assert custom_pg_engine.pool.size() == 20
    assert custom_pg_engine.pool._max_overflow == 0
    assert custom_pg_engine.pool._pool.use_lifo is True

    sqlite_engine = _build_engine("sqlite://")
    assert isinstance(sqlite_engine.pool, StaticPool)


def test_web_models_and_book_models_foreign_keys_round_trip() -> None:
    """Web models (Auth, Character, Campaign, Encounter) link properly with book_models."""

    from datetime import UTC, datetime, timedelta

    from sqlalchemy import event

    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)

    now = datetime.now(UTC)
    source = Book(name="Last Arc Core Rulebook")
    race = Race(source=source, name="Hume")
    base_class = BaseClass(source=source, name="Warrior")
    goblin = Monster(source=source, name="Goblin Scout", challenge_rating="1/2")

    gm_user = User(
        name="GM Ramza",
        email="ramza@ivalice.example",
        email_verified=True,
    )
    player_user = User(
        name="Agrias",
        email="agrias@ivalice.example",
        email_verified=True,
    )
    auth_account = AuthAccount(
        user=gm_user,
        account_id="ramza@ivalice.example",
        provider_id="credential",
        password="scrypt$salt$hash",
    )
    auth_session = AuthSession(
        user=gm_user,
        token="session-token-123",
        expires_at=now + timedelta(days=7),
    )
    verification = AuthVerification(
        identifier="ramza@ivalice.example",
        value="verify-code-456",
        expires_at=now + timedelta(hours=1),
    )

    character = Character(
        user=player_user,
        name="Agrias Oaks",
        level=5,
        race=race,
        base_class=base_class,
        max_hp=48,
        max_mp=18,
        init_bonus="+3",
    )

    campaign = Campaign(
        creator=gm_user,
        name="War of the Lions",
        description="A tactical campaign across Ivalice.",
        public=True,
    )
    campaign_source = CampaignSource(
        campaign=campaign,
        book=source,
        enabled=True,
    )
    campaign_character = CampaignCharacter(
        campaign=campaign,
        character=character,
        user=player_user,
        active=True,
    )

    encounter = Encounter(
        creator=gm_user,
        name="Ambush at Dorter",
        summary="Archers on the rooftops.",
        player_count=4,
        player_levels=[5, 5, 5, 5],
    )
    encounter_state = EncounterState(
        encounter=encounter,
        status="active",
        round_number=2,
        active_turn_index=1,
        combatants=[
            {
                "instance_id": "goblin-1",
                "type": "monster",
                "name": "Goblin Scout #1",
                "initiative": 14,
                "hp_current": 10,
                "hp_max": 12,
                "mp_current": 0,
                "mp_max": 0,
            }
        ],
    )
    encounter_monster = EncounterMonster(
        encounter=encounter,
        monster=goblin,
        creator=gm_user,
        count=3,
    )
    campaign_encounter = CampaignEncounter(
        campaign=campaign,
        encounter=encounter,
    )

    with Session(engine) as session:
        session.add_all(
            [
                source,
                gm_user,
                player_user,
                auth_account,
                auth_session,
                verification,
                character,
                campaign,
                campaign_source,
                campaign_character,
                encounter,
                encounter_state,
                encounter_monster,
                campaign_encounter,
            ]
        )
        session.commit()

        stored_campaign = session.scalar(
            select(Campaign).where(Campaign.name == "War of the Lions")
        )
        assert stored_campaign is not None
        assert stored_campaign.creator.email == "ramza@ivalice.example"
        assert stored_campaign.public is True
        assert [b.name for b in stored_campaign.sources] == [
            "Last Arc Core Rulebook"
        ]
        assert stored_campaign.campaign_sources[0].enabled is True
        assert [c.name for c in stored_campaign.characters] == ["Agrias Oaks"]
        assert stored_campaign.campaign_characters[0].active is True
        assert stored_campaign.campaign_characters[0].user_id == player_user.id
        assert [e.name for e in stored_campaign.encounters] == [
            "Ambush at Dorter"
        ]

        stored_encounter = stored_campaign.encounters[0]
        assert stored_encounter.player_count == 4
        assert stored_encounter.state is not None
        assert stored_encounter.state.status == "active"
        assert stored_encounter.state.round_number == 2
        assert len(stored_encounter.encounter_monsters) == 1
        assert stored_encounter.encounter_monsters[0].count == 3
        assert stored_encounter.encounter_monsters[0].monster.name == "Goblin Scout"
        assert stored_encounter.encounter_monsters[0].creator_id == gm_user.id


