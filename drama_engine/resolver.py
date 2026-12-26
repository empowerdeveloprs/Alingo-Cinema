def resolve_reaction(scene: dict, listener_state: dict) -> dict:
    """Decide between bitter escalation and graceful de-escalation."""
    bitter_score = scene.get("bitter_score", 0.0)
    pride = listener_state.get("pride", 0.5)
    fatigue = listener_state.get("fatigue", 0.3)
    empathy = listener_state.get("empathy", 0.5)
    trust = listener_state.get("trust", 0.5)

    escalation_index = (bitter_score * 0.5) + (pride * 0.35) + (fatigue * 0.15)
    grace_index = (empathy * 0.55) + (trust * 0.45)

    if escalation_index > grace_index:
        return {"selected": "branch_bitter", "data": scene["reaction_branches"]["branch_bitter"]}
    return {"selected": "branch_grace", "data": scene["reaction_branches"]["branch_grace"]}
