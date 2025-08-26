
"""Optimization utilities for menus and feed formulations."""

from typing import Dict, List, Optional, Union

try:  # pragma: no cover - optional dependency
    from ortools.linear_solver import pywraplp
except Exception:  # pragma: no cover
    pywraplp = None

"""Optimization helpers for menu planning and fish feed formulation."""

from typing import Dict, List, Optional

try:  # pragma: no cover - optional dependency
    from ortools.linear_solver import pywraplp
except Exception:  # pragma: no cover - fallback when ortools missing
    pywraplp = None  # type: ignore



def optimize_menu(
    ingredients: List[Dict],
    requirements: Dict[str, float],
    preferences: Optional[Dict[str, float]] = None,
    caps: Optional[Dict[str, float]] = None,
    inventory: Optional[Dict[str, float]] = None,
    les_client: Optional[object] = None,
) -> Union[Dict[str, float], Dict[str, object]]:
    """Return least-cost human menu meeting nutrient requirements."""
) -> Dict[str, float] | Dict[str, Dict[str, float]]:
    """Create a cost‑minimising meal plan that satisfies nutrient requirements.

    Args:
        ingredients: List of ingredient dictionaries containing ``name``, ``cost`` and
            ``nutrients`` mappings.
        requirements: Mapping of nutrient name to minimum required amount.
        preferences: Optional mapping deducting a value from ingredient cost in the
            objective function (positive values favour an ingredient).
        caps: Optional mapping of ingredient name to an upper bound on its amount.
        inventory: Optional mapping of ingredient name to available stock that can be
            consumed.
        les_client: Optional object exposing ``run_simulation(plan)`` used to obtain
            KPI values for the resulting plan.

    Returns:
        A mapping of ingredient names to the amount required.  If ``les_client`` is
        supplied the return value becomes ``{"plan": mapping, "kpis": kpis}``.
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
    else:
        # Greedy fallback based on cost per nutrient unit
        solution: Dict[str, float] = {ing["name"]: 0.0 for ing in ingredients}
        # Greedy fallback allocation based on adjusted cost per unit nutrient
        solution = {ing["name"]: 0.0 for ing in ingredients}
        for nutrient, minimum in requirements.items():
            remaining = minimum
            sorted_ings = sorted(
                ingredients,
                key=lambda ing: float("inf")
                if ing["nutrients"].get(nutrient, 0) == 0
                else (
                    ing.get("cost", 0) - preferences.get(ing["name"], 0)
                )
                / ing["nutrients"].get(nutrient, 0),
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
                allowed = min(
                    caps.get(name, float("inf")),
                    inventory.get(name, float("inf")),
                )
                available = max(0.0, allowed - solution[name])
                if available <= 0:
                    continue
                take = min(remaining / contrib, available)
                solution[name] += take
                remaining -= take * contrib
                if remaining <= 0:
                    break

    if les_client:
        return {"plan": solution, "kpis": les_client.run_simulation(solution)}

            if remaining > 0:  # pragma: no cover - defensive
                raise ValueError(
                    "Unable to satisfy nutrient requirement without solver"
                )

    if les_client:
        kpis = les_client.run_simulation(solution)
        return {"plan": solution, "kpis": kpis}
    return solution


def optimize_feed(
    ingredients: List[Dict],
    requirements: Dict[str, float],
    caps: Optional[Dict[str, float]] = None,
    inventory: Optional[Dict[str, float]] = None,
    les_client: Optional[object] = None,
) -> Union[Dict[str, float], Dict[str, object]]:
    """Return least-cost fish feed mix meeting nutrient requirements."""

) -> Dict[str, float] | Dict[str, Dict[str, float]]:
    """Formulate a least cost fish feed that satisfies nutrient requirements.

    The inclusion rates of all ingredients sum to one.

    Args:
        ingredients: Ingredient dictionaries with ``name``, ``cost`` and ``nutrients``.
        requirements: Mapping of nutrient name to minimum required amount.
        caps: Optional mapping of ingredient to maximum inclusion fraction.
        inventory: Optional mapping of ingredient to available fraction.
        les_client: Optional object exposing ``run_simulation(plan)``.

    Returns:
        Mapping of ingredient names to inclusion fractions.  If ``les_client`` is supplied
        the return value becomes ``{"plan": mapping, "kpis": kpis}``.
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

        # total inclusion must equal one
        solver.Add(solver.Sum(variables.values()) == 1)

        # minimise cost
        solver.Minimize(
            solver.Sum(
                variables[ing["name"]] * ing.get("cost", 0) for ing in ingredients
            )
        )

        # nutrient constraints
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
    else:
        solution: Dict[str, float] = {ing["name"]: 0.0 for ing in ingredients}

        # Greedy heuristic similar to optimise_menu but normalised to 1
        solution = {ing["name"]: 0.0 for ing in ingredients}

        for nutrient, minimum in requirements.items():
            remaining = minimum
            sorted_ings = sorted(
                ingredients,

                key=lambda ing: float("inf")
                if ing["nutrients"].get(nutrient, 0) == 0
                else ing.get("cost", 0) / ing["nutrients"].get(nutrient, 0),

                key=lambda ing: (
                    float("inf")
                    if ing["nutrients"].get(nutrient, 0) == 0
                    else ing.get("cost", 0)
                    / ing["nutrients"].get(nutrient, 0)
                ),

            )
            for ing in sorted_ings:
                contrib = ing["nutrients"].get(nutrient, 0)
                if contrib <= 0:
                    continue
                name = ing["name"]

                allowed = min(
                    caps.get(name, float("inf")),
                    inventory.get(name, float("inf")),
                )
                allowed = min(caps.get(name, 1.0), inventory.get(name, 1.0))

                available = max(0.0, allowed - solution[name])
                if available <= 0:
                    continue
                take = min(remaining / contrib, available)
                solution[name] += take
                remaining -= take * contrib
                if remaining <= 0:
                    break
        total = sum(solution.values()) or 1.0
        solution = {name: value / total for name, value in solution.items()}
=
            if remaining > 0:  # pragma: no cover - defensive
                raise ValueError(
                    "Unable to satisfy nutrient requirement without solver"
                )

        total = sum(solution.values())
        if total < 1:
            remainder = 1 - total
            for ing in sorted(ingredients, key=lambda i: i.get("cost", 0)):
                name = ing["name"]
                allowed = min(caps.get(name, 1.0), inventory.get(name, 1.0))
                available = max(0.0, allowed - solution[name])
                if available <= 0:
                    continue
                add = min(remainder, available)
                solution[name] += add
                remainder -= add
                if remainder <= 0:
                    break
            if remainder > 1e-9:  # pragma: no cover - defensive
                raise ValueError("Unable to allocate full feed without solver")
        elif total > 1:
            solution = {n: v / total for n, v in solution.items()}


    if les_client:
        return {"plan": solution, "kpis": les_client.run_simulation(solution)}
    return solution

