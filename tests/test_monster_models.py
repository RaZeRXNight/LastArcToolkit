"""Tests for the SQLAlchemy monster schema."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    Ability,
    Base,
    Book,
    Monster,
    MonsterSkill,
    Skill,
    Technick,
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
