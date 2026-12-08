from app.ingest.categories import OTHER, CategoryRule, load_category_map, map_category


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
