"""Build custom-dialogue clips 1-10 from starting-photo txt into a Geiru queue."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
OUT = ROOT / "session" / "queue-projects" / "custom-dialogue-1-10.json"
OUT_REMAINING = ROOT / "session" / "queue-projects" / "custom-dialogue-7-10.json"
START = ROOT / "clips" / "Stills" / "2026-12-09 20-00-32-ef25.png"

WARDROBE = (
    "white knit crew-neck sweater only, nude below the waist, "
    "bare feet with a glossy French pedicure (soft pink nail beds with clean white tips), "
    "and French-manicured fingernails"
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
# Positive locked state only — never "no humping/thrusting" (H3 ban-lists backfire; see H3-prompt-craft §3b).
PELVIS_LOCK = (
    "Her pelvis stays planted on the couch in one fixed lean, and her torso keeps the same angle. "
    "Only the named foot or hand actions change."
)

# (opening, beats, line, hold, mode) mode: zoom_out | static | zoom_in | reveal_feet
SHOTS = [
    (
        "from the chest up, seated on the couch in the white knit sweater, smiling at the camera",
        [
            "brings both feet up with toes pointed down while her pelvis stays planted on the couch",
            "holds both feet pointed down very still",
            "slowly slides one foot down across the top of the other foot",
            "holds the final foot position while her torso keeps the same lean",
        ],
        "Hello my husband, are you going to be a good boy and cum for me today?",
        "with one foot resting across the top of the other, both pointed down, pussy clear, eyes on the lens",
        "zoom_out",
    ),
    (
        "leaned back with one foot resting across the top of the other, toes pointed down, pussy exposed",
        [
            "slowly rotates both feet so the soles face the camera",
            "holds the soles-forward position completely still",
            "keeps her torso in the same planted lean",
            "maintains the long hold",
        ],
        "Vibrate that cock while you stare at the soles of my feet.",
        "with both soles facing the camera, pussy clear, eyes on the lens",
        "static",
    ),
    (
        "leaned back with both soles facing the camera, pussy exposed",
        [
            "holds completely still with soles facing the camera",
            "makes one very small toe adjustment then returns to still",
            "keeps her torso in the same planted lean",
            "holds the pose",
        ],
        "You love watching me dont you my husband.",
        "with both soles facing forward, pussy clear, eyes on the lens",
        "static",
    ),
    (
        "leaned back with soles facing the camera, pussy exposed",
        [
            "holds still",
            "keeps both soles facing the camera",
            "keeps her pelvis planted on the couch",
            "maintains the long still hold",
        ],
        "You love watching your wifes feet and vibrating your cock my dirty little husband.",
        "with soles facing forward and pussy clear, eyes on the lens",
        "static",
    ),
    (
        "leaned back with soles facing the camera, pussy exposed",
        [
            "holds still with soles facing the camera",
            "keeps her feet still and her pelvis planted",
            "maintains the pose",
            "holds through the end",
        ],
        "I love showing my body to you, who do you serve?",
        "with both soles visible and pussy clear, eyes on the lens",
        "static",
    ),
    (
        "leaned back with soles facing the camera, pussy exposed",
        [
            "holds still with soles facing the camera",
            "does one slow toe clench so the soles wrinkle slightly",
            "releases the clench",
            "returns to a still hold with her pelvis planted",
        ],
        "I cant hear you my husband, who does that cock belong to?",
        "with soles facing forward, pussy clear, eyes on the lens",
        "static",
    ),
    (
        "leaned back with soles facing the camera, pussy exposed",
        [
            "brings her right hand into frame with French-manicured nails visible",
            "slowly rubs one sole with her fingertips",
            "keeps her feet still and her pelvis planted while rubbing",
            "holds her hand on the sole",
        ],
        "Thats right, thats my cock and it cums when i say.",
        "with her hand resting on one sole, nails visible, feet still up, eyes on the lens",
        "static",
    ),
    (
        "leaned back with her hand resting on one sole, feet up, pussy exposed",
        [
            "lowers her hand",
            "rotates both feet so they point down and the tops are visible",
            "holds completely still with feet pointed down and pelvis planted",
            "maintains the still pose",
        ],
        "I know you my husband, you want to be inside of me dont you.",
        "with both feet pointed down, tops and toes clear, pussy visible, eyes on the lens",
        "static",
    ),
    (
        "leaned back with both feet pointed down, pussy exposed",
        [
            "holds still while the camera zooms",
            "keeps her feet pointed down and her pelvis planted",
            "maintains the pose during the hold",
            "stays in that same planted lean",
        ],
        "But you will have to wait for me.",
        "with the camera closer on her exposed pussy, feet still pointed down in frame, eyes on the lens",
        "zoom_in",
    ),
    (
        "in a closer framing on her exposed pussy with feet pointed down",
        [
            "holds still as the camera eases back just enough to show her feet",
            "keeps her feet pointed down so the tops and toes are clear",
            "keeps her pelvis planted in the same lean",
            "holds that pussy-and-feet framing through the end",
        ],
        "This is what i want you to cum to.",
        "with the camera framing her exposed pussy and pointed-down feet together, eyes on the lens",
        "reveal_feet",
    ),
]


def prompt(index: int, opening: str, beats: list[str], line: str, hold: str, mode: str) -> str:
    shot = f"[Shot {index}]"
    if index == 1:
        picture_line = (
            f"<Picture 1> is the first frame of {shot}, showing <Subject 1> {opening} "
            "(the exact starting photo)."
        )
        picture_retention = (
            f"<Picture 1> ({shot} first frame): fully_preserved - opening framing before the pull-back.\n"
            "<Picture 4>: partially_preserved - attribute_transfer for feet, French pedicure, and pussy detail only.\n"
            "<Picture 5>: partially_preserved - attribute_transfer for French-pedicure toenails and toe shape only."
        )
        summary = (
            "[keyframe completion + reference generation + audio reference] "
            "One continuous shot that starts on <Picture 1> and zooms out."
        )
        begin = (
            f"The camera begins on the exact framing of <Picture 1>: <Subject 1>, {opening}. "
            "The camera then smoothly zooms out to a wide full-body view from her head to her bare feet and holds. "
            f"As the frame widens, she is revealed in {WARDROBE}, with her pussy bare and visible."
        )
    else:
        picture_line = (
            "<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>."
        )
        picture_retention = (
            "<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state.\n"
            "<Picture 4>: partially_preserved - attribute_transfer for feet, French pedicure, and pussy detail only.\n"
            "<Picture 5>: partially_preserved - attribute_transfer for French-pedicure toenails and toe shape only."
        )
        if mode == "zoom_in":
            summary = (
                "[reference generation + audio reference] One continuous shot with a slow zoom in."
            )
            begin = (
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, then the camera "
                "slowly zooms in on her pussy and holds the closer framing. "
                f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
            )
        elif mode == "reveal_feet":
            summary = (
                "[reference generation + audio reference] One continuous shot that eases back just enough to show her feet."
            )
            begin = (
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, then the camera "
                "slowly zooms out only a little — just enough to fully show her pointed-down bare feet with the French pedicure "
                "while her exposed pussy stays large and central in frame. Do not pull back to a full-body wide shot; "
                "keep a tight mid/lower-body framing of pussy plus feet. "
                f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
            )
        else:
            summary = (
                "[reference generation + audio reference] One continuous static wide shot."
            )
            begin = (
                "The camera holds a static wide full-body shot at the same distance for the whole clip, "
                "with <Subject 1> in view from her head to her bare feet. "
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, "
                "then starts the new actions. "
                f"<Subject 1> remains in {WARDROBE} through the last frame. Her pussy stays bare and visible."
            )

    beat_text = " ".join(
        f"Next, she {beat.rstrip('.')}." if i else f"First she {beat.rstrip('.')}."
        for i, beat in enumerate(beats)
    )
    return f"""subject_definitions:
{FACE} In this shot she wears or shows: {WARDROBE}. Her pussy stays bare and visible{" once revealed" if index == 1 else ""}.
{ROOM}
{picture_line}
{DETAIL}
{PEDI}
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
{summary} <Subject 1> stays alone in <Subject 2>, says one teasing line in the voice timbre of <Audio 1>, then completes a short sequence of distinct physical beats while staying relatively still.

retention_analysis:
<Subject 1> (appears in {shot}): fully_preserved - her face from <Picture 2> and <Picture 3>, her long dark hair, white knit sweater, bare feet with French pedicure, French-manicured fingernails, and the nude-below-waist state described for this shot.
<Subject 2> (appears in {shot}): fully_preserved - the couch, dresser, framed photo, plant, window, and natural indoor light are retained.
{picture_retention}
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 1> without copying the original signal.

detailed_description:
The target video is realistic live-action home video with soft natural window light.
{shot} {begin} {PELVIS_LOCK} Match her French pedicure and foot/pussy detail to <Picture 4> and <Picture 5>. Facing the camera, <Subject 1> (S1), using a low unhurried female voice timbre referenced from <Audio 1> in a confident teasing tone, says, <d>[English] {line}</d> She closes her lips into a satisfied smirk. {beat_text} She finishes {hold} as the clip ends.

overall_soundscape:
Quiet living-room tone continues throughout. Soft fabric and skin sounds as she moves, and one soft breath after her line. No extra spoken words after the tagged dialogue.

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
    for index, (opening, beats, line, hold, mode) in enumerate(SHOTS, 1):
        words = line.split()
        if not 8 <= len(words) <= 18:
            raise SystemExit(f"shot {index} word count {len(words)}: {line!r}")
        text = prompt(index, opening, beats, line, hold, mode)
        if any(row.strip() == "---" for row in text.splitlines()):
            raise SystemExit(f"shot {index} has ---")
        prompts.append(text)
        print(f"shot {index}: {len(words)} words | {line}")

    payload = {
        "name": "Custom dialogue 1-10 (starting photo, pelvis planted)",
        "source": str(START),
        "references": {
            "subject": "her",
            "pictures": [str(path) for path in pictures],
            "picture_roles": ["her", "her", "her", "her"],
            "videos": [],
            "audios": [str(audio)],
        },
        "prompts": prompts,
        "frames": 277,
        "audio_mode": "generated",
        "model": "triprism_w6a8",
        "sparse_start_percent": 0.25,
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")

    # Shots 7-10 for mid-run switch (source filled by the after-shot6 launcher).
    remaining = dict(payload)
    remaining["name"] = "Custom dialogue 7-10 (pelvis planted)"
    remaining["prompts"] = prompts[6:]
    remaining["source"] = str(START)  # placeholder; launcher replaces with Long video.mp4
    OUT_REMAINING.write_text(json.dumps(remaining, indent=2), encoding="utf-8")
    print(f"wrote {OUT_REMAINING} ({len(remaining['prompts'])} prompts)")


if __name__ == "__main__":
    main()
