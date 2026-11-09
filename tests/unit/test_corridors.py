from app.logic.corridors import corridor_margin
from app.logic.roads import RoadParams, fire_width_for


def test_margin_is_wall_gap_plus_half_road_width():
    rp = RoadParams()
    low, high = 15.0, 60.0
    assert corridor_margin(low, rp) == rp.wall_gap_low[0] + fire_width_for(low, rp) / 2.0
    assert corridor_margin(high, rp) == rp.wall_gap_high[0] + fire_width_for(high, rp) / 2.0


def test_margin_grows_with_height_class():
    assert corridor_margin(60.0) > corridor_margin(15.0)


def test_gap_between_two_mid_rise_buildings_fits_fire_road():
    # СП 4.13130 п. 8.1.4, 8.1.6: проезд 4,2 м + два отступа по 5 м = 14,2 м
    gap = corridor_margin(20.0) * 2
    assert abs(gap - 14.2) < 1e-6
