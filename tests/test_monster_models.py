"""Tests for the SQLAlchemy monster schema."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from lastarctoolkit.database.models import (
    Ability,
    Base,
    Monster,
    MonsterSkill,
    Skill,
    Technick,
)


def test_monster_related_records_round_trip() -> None:
    """Abilities, technicks, and skills belong to their monster."""

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)

    monster = Monster(
        name="Owlbear",
        challenge_rating="4",
        attributes={"str": "+5"},
        abilities=[Ability(name="Rend", description="A vicious follow-up attack.")],
        technicks=[Technick(name="Power Attack")],
        skill_links=[
            MonsterSkill(skill=Skill(name="perception"), modifier="+8")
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
