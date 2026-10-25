from app.pipeline.video_provider import FalProvider


def test_veo_duration_mapping_stays_within_supported_values():
    assert FalProvider._kling_duration(4) == "4s"
    assert FalProvider._kling_duration(6) == "6s"
    assert FalProvider._kling_duration(8) == "8s"
