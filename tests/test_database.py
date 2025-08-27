from sqlmodel import Session, SQLModel, create_engine

from app.models import (
    FeedIngredient,
    FeedRequirement,
    Ingredient,
    PersonaRequirement,
)
from app.database import get_menu_inputs, get_feed_inputs


def _setup_engine():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    return engine


def test_get_menu_inputs():
    engine = _setup_engine()
    with Session(engine) as session:
        session.add(
            Ingredient(
                name="carrot",
                cost_per_kg=1.5,
                stock_on_hand=2,
                nutrients={"vitamin": 10},
                preferences={"p1": 0.8},
                cap=3,
            )
        )
        session.add(
            PersonaRequirement(persona="p1", nutrient="vitamin", amount=5)
        )
        session.commit()
        ingredients, requirements, preferences, caps, inventory = get_menu_inputs(
            session, "p1"
        )

    assert ingredients == [
        {"name": "carrot", "cost": 1.5, "nutrients": {"vitamin": 10}}
    ]
    assert requirements == {"vitamin": 5}
    assert preferences == {"carrot": 0.8}
    assert caps == {"carrot": 3}
    assert inventory == {"carrot": 2}


def test_get_feed_inputs():
    engine = _setup_engine()
    with Session(engine) as session:
        session.add(
            FeedIngredient(
                name="corn",
                cost_per_kg=0.5,
                stock_on_hand=10,
                nutrients={"protein": 0.2},
                cap=5,
            )
        )
        session.add(FeedRequirement(nutrient="protein", amount=0.1))
        session.commit()
        ingredients, requirements, caps, inventory = get_feed_inputs(session)

    assert ingredients == [
        {"name": "corn", "cost": 0.5, "nutrients": {"protein": 0.2}}
    ]
    assert requirements == {"protein": 0.1}
    assert caps == {"corn": 5}
    assert inventory == {"corn": 10}
