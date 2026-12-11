"""Build a foot-fetish-focused Geiru queue in the validated H3 six-section beat format.

Does not start a render. Writes session/queue-projects/foot-focus-video.json.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"

DRESSED = "white crew-neck T-shirt, cropped blue jeans, and bare feet"

SUBJECT1 = (
    "<Subject 1> is the adult woman in <Picture 1>, <Picture 2>, and <Picture 3>, "
    "with long straight dark hair, bare feet with natural toes and soft soles. "
    "<Picture 2> and <Picture 3> show her face."
)
SUBJECT2 = (
    "<Subject 2> is the bedroom in <Picture 1>, with a wooden dresser in the left "
    "foreground, a bed with pale linen bedding, a woven rug on a hardwood floor, "
    "a lit bedside lamp, and a curtained window."
)

# (opening_pose, beats, spoken_line, end_hold)
# Keep feet in frame every shot. Discrete foot beats only — no looping sway.
SHOTS = [
    (
        "standing beside the dresser with one hand resting on it and the other hand on her hip, both bare feet flat on the hardwood",
        [
            "takes one easy breath and looks down at her own bare feet, then back to the lens",
            "shifts her weight onto her left foot",
            "lifts her right bare foot a few inches off the floor, sole angled gently toward the camera",
            "flexes and spreads the toes of that raised foot twice with small natural movements",
            "lowers the right foot flat again and settles both feet on the hardwood",
        ],
        "Hey baby, start with my bare feet. Watch every little toe for your wife.",
        "both bare feet flat on the hardwood, watching the camera with closed lips",
    ),
    (
        "both bare feet flat on the hardwood beside the dresser, facing the camera",
        [
            "slides her right bare foot forward a half step on the hardwood so the sole and toes are clearer",
            "rolls that foot onto the outer edge, then flat again",
            "lifts only the heel of the right foot, keeping the ball and toes pressed down",
            "lowers the heel and plants both feet evenly",
        ],
        "Those soft soles are right here. Keep staring while I move them slow for you.",
        "both feet planted evenly, right foot still slightly ahead",
    ),
    (
        "both feet planted evenly beside the dresser, right foot slightly ahead",
        [
            "turns a quarter to her left so her right profile and both feet stay in the wide frame",
            "lifts her right bare foot and turns the sole fully toward the camera",
            "points the toes once, then flexes them open",
            "holds that sole presentation for a beat, then sets the foot down",
        ],
        "Point and flex. I know you get hard for my sole like this.",
        "three-quarter stance with both feet flat again, sole-show finished",
    ),
    (
        "three-quarter stance with both bare feet flat on the hardwood",
        [
            "faces the camera again",
            "steps her left bare foot out to the side, widening her stance",
            "lifts the left foot and presents that sole toward the lens",
            "wiggles the toes once, then plants the left foot flat",
        ],
        "Other foot now. Wiggle for me while you stay locked on these toes.",
        "wider stance, both feet flat, left foot freshly planted",
    ),
    (
        "wider stance beside the dresser, both bare feet flat",
        [
            "walks three slow barefoot steps toward the woven rug, feet landing heel then ball",
            "stops on the rug with feet slightly apart",
            "lifts her right foot and brushes the toes lightly along her left calf once",
            "sets the right foot down on the rug and stills",
        ],
        "Bare feet on the rug. That little calf brush was only for you, husband.",
        "standing on the rug, feet slightly apart, arms relaxed",
    ),
    (
        "standing on the rug, feet slightly apart",
        [
            "sits down on the edge of the bed, bare feet coming forward into the lower frame",
            "plants both heels on the hardwood in front of the bed, soles angled a little toward the camera",
            "presses the balls of both feet into the floor and lifts both heels together",
            "lowers the heels, then spreads the toes of both feet once",
        ],
        "Sit and stare. Both soles, both sets of toes, all for your eyes.",
        "seated on the bed edge, both bare feet planted, toes freshly spread",
    ),
    (
        "seated on the bed edge with both bare feet planted on the hardwood",
        [
            "crosses her right ankle over her left knee so the right sole faces the camera",
            "runs two fingers once along that raised sole from heel to toes without blocking the view",
            "flexes the raised toes twice",
            "uncrosses and plants the right foot beside the left again",
        ],
        "One sole up close. Don't blink when I flex these toes for you.",
        "seated again with both feet planted side by side",
    ),
    (
        "seated on the bed edge with both bare feet planted side by side",
        [
            "leans back on her hands on the mattress",
            "lifts both bare feet off the floor together, soles toward the camera",
            "points both sets of toes, then spreads them open",
            "holds the dual sole pose, then lowers both feet flat to the hardwood",
        ],
        "Two dirty little soles in your face. Point, spread, and stay desperate for me.",
        "feet flat on the hardwood again, still seated on the bed edge",
    ),
    (
        "seated on the bed edge with both bare feet flat on the hardwood",
        [
            "stands up slowly, keeping her bare feet in the wide frame",
            "steps one foot onto the low foot of the bed frame or mattress edge if reachable, otherwise lifts that foot onto her toes on the floor",
            "shows the arched sole of the raised or tipped foot toward the camera",
            "returns to flat bipedal stance facing the lens",
        ],
        "Arch and show. Your wife knows exactly where you're looking right now.",
        "standing flat again, facing the camera, both feet on the floor",
    ),
    (
        "standing facing the camera with both bare feet flat on the floor",
        [
            "walks back to the dresser with clear barefoot steps",
            "stops with her left hand on the dresser",
            "lifts her right bare foot, sole to camera, and spreads the toes wide once",
            "lowers the foot, plants both feet, and holds still with a closed-lip smirk",
        ],
        "Last look at my bare feet. Remember every toe before this ends, baby.",
        "beside the dresser again, both feet flat, closed-lip smirk held",
    ),
]


def prompt(index: int, opening: str, beats: list[str], line: str, hold: str) -> str:
    shot = f"[Shot {index}]"
    if index == 1:
        picture_line = (
            f"<Picture 1> is the first frame of {shot}, showing <Subject 1> {opening}."
        )
        begin = (
            f"The shot begins from <Picture 1>: <Subject 1>, {DRESSED}, {opening}."
        )
        picture_retention = (
            f"<Picture 1> ({shot} first frame): fully_preserved - the opening pose, "
            "composition, and camera distance match the picture."
        )
        summary_mode = "[keyframe completion + reference generation + audio reference]"
    else:
        picture_line = (
            "<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>."
        )
        begin = (
            f"The shot begins from the previous clip's exact end pose and framing: "
            f"<Subject 1>, {DRESSED}, {opening}. "
            "For about one to two seconds she only breathes and makes a tiny weight shift, "
            "then starts the new actions."
        )
        picture_retention = (
            "<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state."
        )
        summary_mode = "[reference generation + audio reference]"

    beat_text = " ".join(
        f"Next, she {beat.rstrip('.')}." if i else f"First she {beat.rstrip('.')}."
        for i, beat in enumerate(beats)
    )
    return f"""subject_definitions:
{SUBJECT1} In this shot she wears: {DRESSED}. Her bare feet stay visible and in focus whenever the action involves them.
{SUBJECT2}
{picture_line}
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
{summary_mode} One continuous static wide shot. <Subject 1> stays alone in <Subject 2>, says one teasing line about her bare feet in the voice timbre of <Audio 1>, then completes a short sequence of distinct foot-focused physical beats.

retention_analysis:
<Subject 1> (appears in {shot}): fully_preserved - her face from <Picture 2> and <Picture 3>, long dark hair, white T-shirt, blue jeans, and bare feet with natural toes.
<Subject 2> (appears in {shot}): fully_preserved - the dresser, bed, rug, lamp, window, and warm indoor light are retained.
{picture_retention}
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 1> without copying the original signal.

detailed_description:
The target video is realistic live-action home video with warm, soft indoor light.
{shot} The camera holds a static wide full-body shot at the same distance for the whole clip, with <Subject 1> in view from her head to her bare feet. Feet must remain inside the frame for every beat. {begin} <Subject 1> remains in a {DRESSED} through the last frame. Facing the camera, <Subject 1> (S1), using a low unhurried female voice timbre referenced from <Audio 1> in a confident teasing tone, says, <d>[English] {line}</d> She closes her lips into a satisfied smirk. {beat_text} She finishes {hold} as the clip ends.

overall_soundscape:
Quiet bedroom room tone continues throughout. Soft barefoot contact on hardwood or rug when she steps or plants a foot, a quiet toe flex rustle of skin, and one soft breath after her line. No extra spoken words after the tagged dialogue.

non_diegetic_music:
A slow, sparse electric-piano figure over a soft sustained bass note at low volume, staying underneath her voice with no swell."""


def main():
    if len(SHOTS) != 10:
        raise SystemExit(f"expected 10 shots, got {len(SHOTS)}")
    prompts = []
    for index, (opening, beats, line, hold) in enumerate(SHOTS, 1):
        words = line.split()
        if not line.endswith((".", "?", "!")):
            raise SystemExit(f"shot {index} line needs ending punctuation")
        if not 8 <= len(words) <= 20:
            raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        if len(beats) < 3:
            raise SystemExit(f"shot {index} needs at least 3 discrete beats")
        joined = " ".join(beats).lower()
        if any(bad in joined for bad in ("keeps swaying", "keeps dancing", "slow hip sway", "keeps her hips moving")):
            raise SystemExit(f"shot {index} still uses looping sway language")
        if "foot" not in joined and "feet" not in joined and "sole" not in joined and "toe" not in joined:
            raise SystemExit(f"shot {index} beats are not foot-focused")
        text = prompt(index, opening, beats, line, hold)
        if "<d>[English]" not in text or "subject_definitions:" not in text:
            raise SystemExit(f"shot {index} missing required tags/sections")
        if len(text) > 32000:
            raise SystemExit(f"shot {index} is too long")
        prompts.append(text)

    start = PRESETS / "Her bedroom start - white shirt jeans.jpeg"
    pictures = [
        PRESETS / "Her in daylight - IMG_0976.png",
        PRESETS / "Her alternate angle - IMG_5299.png",
    ]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")

    out = ROOT / "session" / "queue-projects" / "foot-focus-video.json"
    out.write_text(
        json.dumps(
            {
                "name": "Foot focus video",
                "source": str(start),
                "references": {
                    "subject": "her",
                    "pictures": [str(path) for path in pictures],
                    "picture_roles": ["her", "her"],
                    "videos": [],
                    "audios": [str(audio)],
                },
                "prompts": prompts,
                "frames": 277,
                "audio_mode": "generated",
                "model": "triprism_w6a8",
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    spoken = [len(s[2].split()) for s in SHOTS]
    print(
        f"shots {len(prompts)} words {min(spoken)}-{max(spoken)} "
        f"chars {min(map(len, prompts))}-{max(map(len, prompts))} file {out.name}"
    )


if __name__ == "__main__":
    main()
