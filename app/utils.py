"""Utility helpers for the aquaponics application."""

from __future__ import annotations

from typing import Dict, TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - imported for type hints only
    from sqlmodel import Session


def tan_load_check(protein_feed_g: float, biofilter_cap_g: float) -> tuple[float, bool]:
    """Evaluate if the biofilter can handle TAN generated from protein feed.

    Approximately 9.2% of feed protein is converted to total ammonia nitrogen
    (TAN). This function estimates TAN load and compares it to the biofilter
    capacity.
    """

    if biofilter_cap_g <= 0:
        raise ValueError("biofilter_cap_g must be positive")

    tan_produced = protein_feed_g * 0.092
    utilization_pct = (tan_produced / biofilter_cap_g) * 100
    return utilization_pct, utilization_pct <= 100


# These callables are loaded lazily so that tests can monkeypatch them.
get_menu_inputs = None
optimize_menu = None
get_feed_inputs = None
optimize_feed = None


def run_optimizations(session: "Session", persona: str) -> Dict[str, Dict[str, float]]:
    """Run both menu and feed optimizations and aggregate the results."""

    global get_feed_inputs, get_menu_inputs, optimize_feed, optimize_menu

    if any(
        func is None
        for func in (get_menu_inputs, optimize_menu, get_feed_inputs, optimize_feed)
    ):
        try:  # Local imports keep optional dependencies optional
            from .database import (
                get_feed_inputs as _get_feed_inputs,
                get_menu_inputs as _get_menu_inputs,
            )
            from .optimization import (
                optimize_feed as _optimize_feed,
                optimize_menu as _optimize_menu,
            )
        except ImportError as exc:  # pragma: no cover - depends on optional package
            raise ImportError(
                "run_optimizations requires SQLModel and related optional dependencies"
            ) from exc

        get_menu_inputs = _get_menu_inputs
        optimize_menu = _optimize_menu
        get_feed_inputs = _get_feed_inputs
        optimize_feed = _optimize_feed

    menu_inputs = get_menu_inputs(session, persona)
    menu_solution = optimize_menu(*menu_inputs)

    feed_inputs = get_feed_inputs(session)
    feed_solution = optimize_feed(*feed_inputs)

    return {"menu": menu_solution, "feed": feed_solution}


def _cli(persona: str) -> None:  # pragma: no cover - convenience utility
    """Simple CLI for running both optimizers."""

    from .database import get_engine
    from sqlmodel import Session

    engine = get_engine()
    with Session(engine) as session:
        result = run_optimizations(session, persona)
    print(result)


if __name__ == "__main__":  # pragma: no cover - manual utility
    import argparse

    parser = argparse.ArgumentParser(description="Run optimizations")
    parser.add_argument("persona", help="Persona name for menu optimization")
    args = parser.parse_args()
    _cli(args.persona)

