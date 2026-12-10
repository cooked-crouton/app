from utils.constraints import MAX_CONSTRAINTS, selected_constraints


def test_nothing_selected_gives_no_constraint():
    assert selected_constraints({}) == []
    assert selected_constraints({"allergies": [], "diets": [], "other_constraints": " , "}) == []


def test_allergies_diets_and_free_text_are_combined():
    state = {
        "allergies": ["gluten", "nuts"],
        "diets": ["vegetarian"],
        "other_constraints": " No Pork,spicy , ",
    }
    assert selected_constraints(state) == [
        "no gluten",
        "no nuts",
        "vegetarian",
        "no pork",
        "spicy",
    ]


def test_duplicates_are_dropped_and_the_list_is_capped():
    text = ", ".join(["no gluten"] + [f"c{n}" for n in range(30)])
    constraints = selected_constraints({"allergies": ["gluten"], "other_constraints": text})
    assert constraints[:2] == ["no gluten", "c0"]
    assert len(constraints) == MAX_CONSTRAINTS
