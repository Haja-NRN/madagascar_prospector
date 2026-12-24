import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import Prospect
from processing.normalizer import normalize_name
from processing.deduplicator import deduplicate
from processing.scoring import score_prospect


def make_prospect(**kwargs) -> Prospect:
    p = Prospect(**kwargs)
    p._normalized_name = normalize_name(p.business_name)
    score_prospect(p)
    return p


def test_dedup_by_osm_id():
    p1 = make_prospect(business_name="Hotel A", osm_id="123", osm_type="node", city="Antananarivo")
    p2 = make_prospect(business_name="Hotel A", osm_id="123", osm_type="node", city="Antananarivo")
    result, removed = deduplicate([p1, p2])
    assert len(result) == 1
    assert removed == 1


def test_dedup_by_phone():
    p1 = make_prospect(business_name="Hotel B", osm_id="1", osm_type="node", phone="+261341234567")
    p2 = make_prospect(business_name="Hotel B Tana", osm_id="2", osm_type="node", phone="+261341234567")
    result, removed = deduplicate([p1, p2])
    assert len(result) == 1
    assert removed == 1


def test_dedup_by_domain():
    p1 = make_prospect(business_name="Restaurant C", osm_id="1", osm_type="node", domain="restaurant-c.mg")
    p2 = make_prospect(business_name="Restaurant C Tana", osm_id="2", osm_type="node", domain="restaurant-c.mg")
    result, removed = deduplicate([p1, p2])
    assert len(result) == 1
    assert removed == 1


def test_dedup_by_name_and_city():
    p1 = make_prospect(business_name="Hotel Colbert", osm_id="1", osm_type="node", city="Antananarivo")
    p2 = make_prospect(business_name="HOTEL COLBERT", osm_id="2", osm_type="node", city="Antananarivo")
    result, removed = deduplicate([p1, p2])
    assert len(result) == 1
    assert removed == 1


def test_no_dedup_for_different_businesses():
    p1 = make_prospect(business_name="Hotel Colbert", osm_id="1", osm_type="node", city="Antananarivo")
    p2 = make_prospect(business_name="Hotel Ivoloina", osm_id="2", osm_type="node", city="Toamasina")
    result, removed = deduplicate([p1, p2])
    assert len(result) == 2
    assert removed == 0


def test_dedup_keeps_most_complete_record():
    p1 = make_prospect(
        business_name="Hotel D", osm_id="1", osm_type="node",
        city="Antananarivo", phone="+261341234567",
    )
    p2 = make_prospect(
        business_name="Hotel D", osm_id="1", osm_type="node",
        city="Antananarivo", phone="+261341234567",
        email="contact@hoteld.mg", website="https://hoteld.mg",
    )
    result, removed = deduplicate([p1, p2])
    assert len(result) == 1
    assert result[0].email == "contact@hoteld.mg"
    assert result[0].website == "https://hoteld.mg"


if __name__ == "__main__":
    test_dedup_by_osm_id()
    test_dedup_by_phone()
    test_dedup_by_domain()
    test_dedup_by_name_and_city()
    test_no_dedup_for_different_businesses()
    test_dedup_keeps_most_complete_record()
    print("test_deduplicator.py: OK")
