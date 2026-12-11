"""Measure sampled scene visibility without writing rendered frames."""

from fractions import Fraction


def audit_scene(scene, fps):
    from PIL import Image, ImageChops

    fps = Fraction(fps)
    if not 0 < fps <= 240:
        raise ValueError("Expected FPS greater than zero and at most 240")
    entities = {name: {"enabled_samples": 0, "fully_hidden_samples": 0,
                       "max_camera_loss_pct": 0, "max_mask_loss_pct": 0,
                       "max_layer_loss_pct": 0}
                for name, _, _ in scene.entities}
    samples = 0
    step = 1000 / fps
    while (time := samples * step) < scene.duration_ms:
        covered = Image.new("L", scene.size)
        for name, sprite, (x, y), original in reversed(list(scene.drawables_at(time))):
            record = entities[name]
            record["enabled_samples"] += 1
            box = (max(0, -x), max(0, -y),
                   min(sprite.width, scene.size[0] - x),
                   min(sprite.height, scene.size[1] - y))
            total = sum(original.histogram()[1:])
            in_view = after_mask = visible = 0
            if box[0] < box[2] and box[1] < box[3]:
                in_view = sum(original.crop(box).histogram()[1:])
                alpha = sprite.getchannel("A").crop(box)
                after_mask = sum(alpha.histogram()[1:])
                bounds = (x + box[0], y + box[1], x + box[2], y + box[3])
                remaining = ImageChops.subtract(alpha, covered.crop(bounds))
                visible = sum(remaining.histogram()[1:])
                covered.paste(255, bounds, alpha.point(lambda value: 255 if value == 255 else 0))
            if not visible:
                record["fully_hidden_samples"] += 1
            if total:
                for key, count in (("camera", total - in_view),
                                   ("mask", in_view - after_mask),
                                   ("layer", after_mask - visible)):
                    field = f"max_{key}_loss_pct"
                    record[field] = max(record[field], round(100 * count / total, 2))
        samples += 1
    return {"fps": str(fps), "samples": samples, "entities": entities}

