from __future__ import annotations

from disktool.core import presets as presets_mod
from disktool.core import registry


def test_format_ids_unique():
    ids = [spec.id for spec in registry.FORMATS]
    assert len(ids) == len(set(ids))


def test_every_preset_uses_a_writable_format():
    for preset in presets_mod.PRESETS:
        spec = registry.get_format(preset.format)
        assert spec.can_write, f"preset {preset.id} targets read-only {spec.id}"


def test_preset_options_exist_on_format():
    for preset in presets_mod.PRESETS:
        spec = registry.get_format(preset.format)
        declared = {option.key for option in spec.options}
        for key in preset.options:
            assert key in declared, f"{preset.id}: unknown option {key!r} on {spec.id}"


def test_option_defaults_are_valid_choices():
    for spec in registry.FORMATS:
        for option in spec.options:
            if option.kind == "choice" and option.default is not None:
                assert option.default in option.choices, f"{spec.id}.{option.key}"


def test_version_gating_hides_new_options():
    old = registry.visible_options("qcow2", (4, 2, 0))
    new = registry.visible_options("qcow2", (8, 0, 0))
    assert "compression_type" not in {option.key for option in old}
    assert "compression_type" in {option.key for option in new}


def test_read_only_formats_are_marked():
    assert registry.get_format("dmg").can_write is False
    assert registry.get_format("qcow2").can_write is True
