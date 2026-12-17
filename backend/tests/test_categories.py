from app.ingest.categories import NON_FOOD, OTHER, CategoryRule, load_category_map, looks_like_cosmetic, map_category


def test_specific_category_wins() -> None:
    rules = load_category_map()
    assert map_category(["en:snacks", "en:sweet-snacks", "en:biscuits"], rules) == "Biscuits"
    # Order in the tag list does not matter when priorities differ.
    assert map_category(["en:biscuits", "en:snacks"], rules) == "Biscuits"


def test_unmapped_tags_give_other() -> None:
    rules = load_category_map()
    assert map_category(["en:something-nobody-mapped", "xx:unknown"], rules) == OTHER
    assert map_category([], rules) == OTHER


def test_tie_goes_to_the_later_tag() -> None:
    rules = {"en:a": CategoryRule("A", 20), "en:b": CategoryRule("B", 20)}
    assert map_category(["en:a", "en:b"], rules) == "B"


def test_map_covers_the_sample_categories() -> None:
    categories = {rule.category for rule in load_category_map().values()}
    for sample in (
        "Snacks",
        "Chocolates",
        "Breakfast cereals",
        "Instant foods",
        "Sauces",
        "Biscuits",
        "Spreads",
        "Beverages",
        "Breads",
    ):
        assert sample in categories


def test_a_non_food_tag_wins_over_any_food_tag() -> None:
    rules = load_category_map()
    assert map_category(["en:plant-based-foods", "en:biscuits", "en:shampoos"], rules) == NON_FOOD
    assert map_category(["en:non-food-products", "en:snacks"], rules) == NON_FOOD


def test_cosmetic_ingredient_lists() -> None:
    assert looks_like_cosmetic(["Aqua, Sodium Laureth Sulfate, Cocamidopropyl Betaine, Parfum"])
    assert looks_like_cosmetic(["Calcium carbonate, Sorbitol, Sodium monofluorophosphate"])
    assert looks_like_cosmetic(["Aqua, Glycerin, Parfum"])  # two weaker markers
    # "Aqua" alone is a sauce's water; parabens are permitted food preservatives.
    assert not looks_like_cosmetic(["Aqua, Red chilli, Salt, Acetic acid"])
    assert not looks_like_cosmetic(["Sugar, Liquid glucose, Methylparaben, Propylparaben"])
    # Food additives that cosmetics share: fluoridated salt, E900 in frying oil, E385 in a sauce.
    assert not looks_like_cosmetic(["Salt, Potassium iodate, Sodium fluoride"])
    assert not looks_like_cosmetic(["Aqua, Tomato, Sugar, Dimethicone, Disodium EDTA"])
