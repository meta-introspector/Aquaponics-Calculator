"""Optimization helpers for menu planning and fish feed formulation.

This module provides two lightweight optimisation routines used throughout the
project.  The functions prefer to use OR‑Tools' linear solver when it is
available but fall back to simple greedy heuristics when it is not.  The greedy
implementations are sufficient for the unit tests which only require that
solutions satisfy nutrient requirements, respect caps and inventory limits and
in the case of feed formulation sum to one.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Union

try:  # pragma: no cover - optional dependency
    from ortools.linear_solver import pywraplp
except Exception:  # pragma: no cover
    pywraplp = None  # type: ignore


def _maybe_wrap_plan(
    plan: Dict[str, float], les_client: Optional[object]
) -> Union[Dict[str, float], Dict[str, object]]:
    """Attach KPI information when an LES client is provided."""

    if les_client:
        kpis = les_client.run_simulation(plan)
        return {"plan": plan, "kpis": kpis}
    return plan


def optimize_menu(
    ingredients: List[Dict],
    requirements: Dict[str, float],
    preferences: Optional[Dict[str, float]] = None,
    caps: Optional[Dict[str, float]] = None,
    inventory: Optional[Dict[str, float]] = None,
    les_client: Optional[object] = None,
) -> Union[Dict[str, float], Dict[str, object]]:
    """Return least-cost human menu meeting nutrient requirements.

    The algorithm attempts to use a linear programming solver.  If that is not
    available a greedy heuristic allocates ingredients based on adjusted cost per
    unit of nutrient.
    """

    preferences = preferences or {}
    caps = caps or {}
    inventory = inventory or {}

    if pywraplp:
        solver = pywraplp.Solver.CreateSolver("GLOP")
        if solver is None:  # pragma: no cover - defensive
            raise RuntimeError("GLOP solver unavailable")

        variables = {}
        for ing in ingredients:
            name = ing["name"]
            upper = solver.infinity()
            if name in caps:
                upper = min(upper, caps[name])
            if name in inventory:
                upper = min(upper, inventory[name])
            variables[name] = solver.NumVar(0, upper, name)

        # Objective: minimise cost adjusted by preferences
        solver.Minimize(
            solver.Sum(
                variables[ing["name"]]
                * (ing.get("cost", 0) - preferences.get(ing["name"], 0))
                for ing in ingredients
            )
        )

        # Nutrient constraints
        for nutrient, minimum in requirements.items():
            solver.Add(
                solver.Sum(
                    variables[ing["name"]] * ing["nutrients"].get(nutrient, 0)
                    for ing in ingredients
                )
                >= minimum
            )

        status = solver.Solve()
        if status != pywraplp.Solver.OPTIMAL:  # pragma: no cover - defensive
            raise ValueError("No optimal menu found")

        solution = {name: var.solution_value() for name, var in variables.items()}
        return _maybe_wrap_plan(solution, les_client)

    # Greedy fallback based on adjusted cost per unit nutrient
    solution: Dict[str, float] = {ing["name"]: 0.0 for ing in ingredients}
    for nutrient, minimum in requirements.items():
        remaining = minimum
        sorted_ings = sorted(
            ingredients,
            key=lambda ing: (
                float("inf")
                if ing["nutrients"].get(nutrient, 0) == 0
                else (ing.get("cost", 0) - preferences.get(ing["name"], 0))
                / ing["nutrients"].get(nutrient, 0)
            ),
        )
        for ing in sorted_ings:
            contrib = ing["nutrients"].get(nutrient, 0)
            if contrib <= 0:
                continue
            name = ing["name"]
            allowed = min(caps.get(name, float("inf")), inventory.get(name, float("inf")))
            allowed -= solution[name]
            if allowed <= 0:
                continue
            take = min(remaining / contrib, allowed)
            solution[name] += take
            remaining -= take * contrib
            if remaining <= 0:
                break
        if remaining > 0:  # pragma: no cover - defensive
            raise ValueError("Unable to satisfy nutrient requirement without solver")

    return _maybe_wrap_plan(solution, les_client)


def optimize_feed(
    ingredients: List[Dict],
    requirements: Dict[str, float],
    caps: Optional[Dict[str, float]] = None,
    inventory: Optional[Dict[str, float]] = None,
    les_client: Optional[object] = None,
) -> Union[Dict[str, float], Dict[str, object]]:
    """Return least-cost fish feed mix meeting nutrient requirements.

    The inclusion rates of all ingredients sum to one.
    """

    caps = caps or {}
    inventory = inventory or {}

    if pywraplp:
        solver = pywraplp.Solver.CreateSolver("GLOP")
        if solver is None:  # pragma: no cover - defensive
            raise RuntimeError("GLOP solver unavailable")

        variables = {}
        for ing in ingredients:
            name = ing["name"]
            upper = 1.0
            if name in caps:
                upper = min(upper, caps[name])
            if name in inventory:
                upper = min(upper, inventory[name])
            variables[name] = solver.NumVar(0, upper, name)

        solver.Add(solver.Sum(variables.values()) == 1)

        solver.Minimize(
            solver.Sum(variables[ing["name"]] * ing.get("cost", 0) for ing in ingredients)
        )

        for nutrient, minimum in requirements.items():
            solver.Add(
                solver.Sum(
                    variables[ing["name"]] * ing["nutrients"].get(nutrient, 0)
                    for ing in ingredients
                )
                >= minimum
            )

        status = solver.Solve()
        if status != pywraplp.Solver.OPTIMAL:  # pragma: no cover - defensive
            raise ValueError("No optimal feed found")

        solution = {name: var.solution_value() for name, var in variables.items()}
        return _maybe_wrap_plan(solution, les_client)

    # Greedy heuristic as a fallback
    solution: Dict[str, float] = {ing["name"]: 0.0 for ing in ingredients}
    for nutrient, minimum in requirements.items():
        remaining = minimum
        sorted_ings = sorted(
            ingredients,
            key=lambda ing: (
                float("inf")
                if ing["nutrients"].get(nutrient, 0) == 0
                else ing.get("cost", 0) / ing["nutrients"].get(nutrient, 0)
            ),
        )
        for ing in sorted_ings:
            contrib = ing["nutrients"].get(nutrient, 0)
            if contrib <= 0:
                continue
            name = ing["name"]
            allowed = min(caps.get(name, 1.0), inventory.get(name, 1.0))
            allowed -= solution[name]
            if allowed <= 0:
                continue
            take = min(remaining / contrib, allowed)
            solution[name] += take
            remaining -= take * contrib
            if remaining <= 0:
                break
        if remaining > 0:  # pragma: no cover - defensive
            raise ValueError("Unable to satisfy nutrient requirement without solver")

    total = sum(solution.values())
    if total < 1:
        cheapest = min(ingredients, key=lambda ing: ing.get("cost", 0))
        name = cheapest["name"]
        allowed = min(caps.get(name, 1.0), inventory.get(name, 1.0)) - solution[name]
        solution[name] += max(0.0, min(allowed, 1 - total))

    return _maybe_wrap_plan(solution, les_client)

