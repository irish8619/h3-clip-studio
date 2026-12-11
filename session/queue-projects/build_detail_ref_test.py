"""10-clip detail-ref test: feet/pussy + French pedicure refs + dense-first sparse."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
OUT = ROOT / "session" / "queue-projects" / "detail-ref-test-1-10.json"
START = ROOT / "clips" / "Stills" / "2026-12-09 20-00-32-ef25.png"

WARDROBE = (
    "white knit crew-neck sweater only, nude below the waist, "
    "bare feet with a glossy French pedicure (soft pink nail beds with clean white tips)"
)
FACE = (
    "<Subject 1> is the adult woman in <Picture 1>, <Picture 2>, and <Picture 3>, "
    "with long straight dark hair. <Picture 2> and <Picture 3> show her face."
)
ROOM = (
    "<Subject 2> is the living room in <Picture 1>, with a light-colored couch, "
    "wooden dresser, framed photo on the wall, potted plant, and large window with natural light."
)
DETAIL = (
    "<Picture 4> is a close body-detail reference of <Subject 1>'s bare feet with French pedicure "
    "and her exposed pussy in a pulled-back pose. Use it with partially_preserved / attribute_transfer "
    "for foot shape, French pedicure, skin texture, and pussy appearance only — not for framing or wardrobe."
)
PEDI = (
    "<Picture 5> is a close French-pedicure toe reference for <Subject 1>. "
    "Use it with attribute_transfer for toenail color, white tips, and toe shape only."
)

# (opening, beats, line, hold, zoom)
SHOTS = [
    (
        "from the chest up, seated on the couch in the white knit sweater, smiling at the camera",
        [
            "places both bare feet flat on the floor and rises onto her tiptoes so her French-pedicure toes point",
            "leans back against the couch and lifts both feet off the floor",
            "pulls her knees up and back toward her shoulders with toes still pointed, fully exposing her pussy",
            "holds that pulled-back pose with legs spread and eyes on the lens",
        ],
        "Watch what I do with these feet for you, baby.",
        "holding that pulled-back pose with legs spread, feet in the air, toes pointed, eyes on the lens",
        True,
    ),
    (
        "leaned back on the couch, legs spread, both feet pulled up and back with toes pointed, pussy fully exposed",
        [
            "spreads her knees a little wider",
            "points her toes harder so the French pedicure tips catch the light",
            "rocks her hips forward once",
            "holds both feet higher so the soles face the camera more",
        ],
        "Get closer and look at both of them for me.",
        "holding the pulled-back pose with soles angled toward the lens",
        False,
    ),
    (
        "leaned back, legs spread, both feet pulled up with soles angled toward the camera, pussy exposed",
        [
            "extends her right foot farther toward the camera",
            "spreads the toes of her right foot",
            "curls those toes then points them again",
            "brings the right sole closer to her pussy",
        ],
        "Lick the right sole first. Take your time.",
        "holding her right foot extended with toes spread and her left foot still pulled back",
        False,
    ),
    (
        "leaned back, right foot extended toward the camera with toes spread, left foot pulled back, pussy exposed",
        [
            "draws her right foot back",
            "extends her left foot toward the camera",
            "spreads the toes of her left foot",
            "points those toes sharply",
        ],
        "Now the left one. Same way for your wife.",
        "holding her left foot extended with toes spread and her right foot pulled back beside her pussy",
        False,
    ),
    (
        "leaned back, left foot extended with toes spread, right foot back near her pussy, legs open",
        [
            "brings both feet in closer to her body",
            "places the soles on either side of her pussy",
            "presses them lightly against her inner thighs",
            "spreads her toes on both feet",
        ],
        "Put them both right here beside my pussy.",
        "holding both French-pedicure soles framing her exposed pussy",
        False,
    ),
    (
        "leaned back, both soles framing her exposed pussy, toes spread",
        [
            "slides her right sole inward over her pussy",
            "presses the ball of her foot down gently",
            "rocks her hips once against it",
            "keeps her left foot framing the side",
        ],
        "Slide one across it. Slow and steady for me.",
        "with her right sole resting on her pussy and left foot beside it, toes pointed",
        False,
    ),
    (
        "leaned back, right sole on her pussy, left foot beside it, toes pointed",
        [
            "lifts her right foot off her pussy",
            "places her left sole onto her pussy",
            "presses down with the ball of her left foot",
            "extends her right foot toward the camera",
        ],
        "Switch feet for me now. Keep watching every single move.",
        "with her left sole on her pussy and right foot extended, toes pointed",
        False,
    ),
    (
        "leaned back, left sole on her pussy, right foot extended, toes pointed",
        [
            "curls the toes of her left foot against her pussy",
            "curls the toes of her right foot",
            "makes one slow small circle with her hips",
            "relaxes then re-curls both sets of toes",
        ],
        "Curl them for me. Don't look away now.",
        "holding both feet with toes curled, left sole still on her pussy",
        False,
    ),
    (
        "leaned back, left sole on her pussy, both sets of toes curled",
        [
            "lifts both feet higher toward the camera",
            "points her toes sharply",
            "spreads her knees wider",
            "pulls her feet back so the soles face forward",
        ],
        "Hold them up higher so you can see everything.",
        "holding both feet high with toes pointed and pussy fully exposed",
        False,
    ),
    (
        "leaned back, both feet held high with toes pointed, pussy fully exposed",
        [
            "spreads her toes on both feet",
            "presses the soles a little closer together",
            "makes one slow hip roll",
            "holds the pose with eyes locked on the camera",
        ],
        "Stay just like this for me and keep staring.",
        "holding both feet high, toes pointed, legs spread, pussy fully exposed",
        False,
    ),
]


def prompt(index: int, opening: str, beats: list[str], line: str, hold: str, zoom: bool) -> str:
    shot = f"[Shot {index}]"
    if index == 1:
        picture_line = (
            f"<Picture 1> is the first frame of {shot}, showing <Subject 1> {opening}."
        )
        begin = (
            f"The shot begins from <Picture 1>: <Subject 1>, {opening}. "
            "The camera smoothly pulls back to a wide full-body view from her head to her bare feet "
            "and holds that distance. As the frame widens, she shifts her hips forward and spreads her knees, "
            f"showing she is in {WARDROBE}, with her pussy bare and visible."
        )
        picture_retention = (
            f"<Picture 1> ({shot} first frame): fully_preserved - opening framing before the pull-back.\n"
            "<Picture 4>: partially_preserved - attribute_transfer for feet, French pedicure, and pussy detail only.\n"
            "<Picture 5>: partially_preserved - attribute_transfer for French-pedicure toenails and toe shape only."
        )
        summary = (
            "[keyframe completion + reference generation + audio reference] "
            "One continuous shot that starts on <Picture 1> and pulls out to a wide full-body view."
        )
        camera = ""
    else:
        picture_line = (
            "<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>."
        )
        begin = (
            f"The shot begins from the previous clip's exact end pose and framing: "
            f"<Subject 1>, {WARDROBE}, {opening}. "
            "For about one to two seconds she only breathes and makes a tiny weight shift, "
            "then starts the new actions."
        )
        picture_retention = (
            "<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state.\n"
            "<Picture 4>: partially_preserved - attribute_transfer for feet, French pedicure, and pussy detail only.\n"
            "<Picture 5>: partially_preserved - attribute_transfer for French-pedicure toenails and toe shape only."
        )
        summary = "[reference generation + audio reference] One continuous static wide shot."
        camera = (
            "The camera holds a static wide full-body shot at the same distance for the whole clip, "
            "with <Subject 1> in view from her head to her bare feet. "
        )

    beat_text = " ".join(
        f"Next, she {beat.rstrip('.')}." if i else f"First she {beat.rstrip('.')}."
        for i, beat in enumerate(beats)
    )
    return f"""subject_definitions:
{FACE} In this shot she wears or shows: {WARDROBE}. Her pussy stays bare and visible.
{ROOM}
{picture_line}
{DETAIL}
{PEDI}
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
{summary} <Subject 1> stays alone in <Subject 2>, says one teasing line in the voice timbre of <Audio 1>, then completes a short sequence of distinct physical beats.

retention_analysis:
<Subject 1> (appears in {shot}): fully_preserved - her face from <Picture 2> and <Picture 3>, her long dark hair, white knit sweater, bare feet with French pedicure, and the nude-below-waist state described for this shot.
<Subject 2> (appears in {shot}): fully_preserved - the couch, dresser, framed photo, plant, window, and natural indoor light are retained.
{picture_retention}
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 1> without copying the original signal.

detailed_description:
The target video is realistic live-action home video with soft natural window light.
{shot} {camera}{begin} <Subject 1> remains in {WARDROBE} through the last frame. Her pussy stays bare and visible. Match her French pedicure and foot/pussy detail to <Picture 4> and <Picture 5>. Facing the camera, <Subject 1> (S1), using a low unhurried female voice timbre referenced from <Audio 1> in a confident teasing tone, says, <d>[English] {line}</d> She closes her lips into a satisfied smirk. {beat_text} She finishes {hold} as the clip ends.

overall_soundscape:
Quiet living-room tone continues throughout. Soft fabric and skin sounds as she moves on the couch, one light foot shift when her feet move, and one soft breath after her line. No extra spoken words after the tagged dialogue.

non_diegetic_music:
A slow, sparse electric-piano figure over a soft sustained bass note at low volume, staying underneath her voice with no swell."""


def main():
    if not START.is_file():
        raise SystemExit(f"missing start still: {START}")
    if len(SHOTS) != 10:
        raise SystemExit(f"expected 10 shots, got {len(SHOTS)}")

    pictures = [
        PRESETS / "Her in daylight - IMG_0976.png",
        PRESETS / "Her alternate angle - IMG_5299.png",
        PRESETS / "Her feet-pussy detail - real pose.png",
        PRESETS / "Her French pedicure tips - IMG_2360.png",
    ]
    audio = PRESETS / "Her voice.wav"
    for path in (*pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")

    prompts = []
    for index, (opening, beats, line, hold, zoom) in enumerate(SHOTS, 1):
        words = line.split()
        if not 8 <= len(words) <= 18:
            raise SystemExit(f"shot {index} word count {len(words)}: {line}")
        text = prompt(index, opening, beats, line, hold, zoom)
        if any(row.strip() == "---" for row in text.splitlines()):
            raise SystemExit(f"shot {index} has ---")
        prompts.append(text)
        print(f"shot {index}: {len(text)} chars | {line}")

    OUT.write_text(
        json.dumps(
            {
                "name": "Detail ref test 1-10 (dense-first sparse)",
                "source": str(START),
                "references": {
                    "subject": "her",
                    "pictures": [str(path) for path in pictures],
                    "picture_roles": ["her", "her", "her", "her"],
                    "videos": [],
                    "audios": [str(audio)],
                },
                "prompts": prompts,
                "frames": 192,
                "audio_mode": "generated",
                "model": "triprism_w6a8",
                "sparse_start_percent": 0.25,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
