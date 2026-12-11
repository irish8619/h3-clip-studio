"""Build custom-dialogue continuation (~7 min) from end of clip 10.

66 clips @ 192 frames, soft wife-tease register, flat sparse (GEIRU_SPARSE_START=0).
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
OUT = ROOT / "session" / "queue-projects" / "custom-dialogue-11-end.json"
START = ROOT / "clips" / "Stills" / "custom-dialogue-shot10-end-for-11.png"
AUDIT = ROOT / "session" / "queue-projects" / "custom-dialogue-11-end-AUDIT.md"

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
PELVIS_LOCK = (
    "Her pelvis stays planted on the couch in one fixed lean, and her torso keeps the same angle. "
    "Only the named foot or hand actions change."
)

# Soft wife-tease only. (opening, beats, line, hold, mode)
# modes: hold | ease | tops | zoom_in
SHOTS: list[tuple[str, list[str], str, str, str]] = [
    # --- 11-20: edge hook (soft) ---
    (
        "in a close mid framing on her exposed pussy with both feet pointed down still in frame",
        ["holds completely still in that close framing", "makes one tiny toe flex", "returns to still", "keeps the planted lean"],
        "You’re already leaking for me aren’t you my husband.",
        "with pussy and pointed-down feet still close in frame, eyes on the lens",
        "hold",
    ),
    (
        "in the same close pussy-and-feet framing, feet pointed down",
        ["holds still", "tilts one ankle a little then freezes", "keeps her pelvis planted", "maintains the hold"],
        "Good boy. Stay aching while you look at your wife.",
        "with the same close pussy-and-feet framing, eyes on the lens",
        "hold",
    ),
    (
        "in the close pussy-and-feet framing, feet pointed down",
        ["holds still", "keeps both feet pointed down", "keeps her pelvis planted", "holds the stare"],
        "I own every drop you make today my husband.",
        "with pussy clear and feet pointed down in frame, eyes on the lens",
        "hold",
    ),
    (
        "in the close pussy-and-feet framing",
        ["holds still with a soft smirk", "keeps her feet pointed down", "keeps her pelvis planted", "maintains the long hold"],
        "Ask me nicely if you can keep going.",
        "with pussy and feet still close, eyes on the lens",
        "hold",
    ),
    (
        "in the close pussy-and-feet framing",
        ["does one slow toe clench so the tops wrinkle slightly", "releases the clench", "returns to still", "keeps her pelvis planted"],
        "Mm. That was cute my husband. Try again softer for me.",
        "with feet pointed down and pussy clear, eyes on the lens",
        "hold",
    ),
    (
        "in the close pussy-and-feet framing",
        ["brings her right hand in with French-manicured nails visible", "rests fingertips on one sole", "holds the touch", "keeps her pelvis planted"],
        "You sound so desperate when you want your wife.",
        "with her hand resting on one sole, pussy still visible, eyes on the lens",
        "hold",
    ),
    (
        "with her hand resting on one sole, feet up, pussy exposed in close framing",
        ["lowers her hand out of the main focus", "keeps both feet pointed down", "holds completely still", "keeps her pelvis planted"],
        "Desperate looks so sweet on you my husband.",
        "with feet pointed down framing her pussy, eyes on the lens",
        "hold",
    ),
    (
        "in the close pussy-and-feet framing, feet pointed down",
        ["holds still while the camera eases slightly closer", "keeps her feet pointed down", "keeps her pelvis planted", "holds the closer frame"],
        "We are nowhere near done with you my husband.",
        "with the camera a little closer on her pussy and feet, eyes on the lens",
        "zoom_in",
    ),
    (
        "in a slightly closer framing on her pussy with feet pointed down",
        ["holds completely still", "breathes once softly", "keeps her pelvis planted", "maintains the closer hold"],
        "Breathe for me. Stroke slow. Keep your eyes on me.",
        "with the closer pussy-and-feet framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still with a warning smirk", "keeps her feet pointed down", "keeps her pelvis planted", "freezes through the end"],
        "If you cum early i will be very disappointed.",
        "with pussy and feet still close, eyes on the lens",
        "hold",
    ),
    # --- 21-35: unique mid reveals (rewritten) ---
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "makes one tiny toe adjustment", "returns to still", "keeps her pelvis planted"],
        "Slow that cock down for me. Match my breath.",
        "with the closer framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds a long still", "keeps both feet pointed down", "keeps her pelvis planted", "maintains the stare"],
        "There… that pace belongs to your wife tonight.",
        "with pussy clear and feet pointed down, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "keeps her torso in the same lean", "keeps her pelvis planted", "holds"],
        "Look at you shaking already, and i barely moved.",
        "with the same closer framing, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "one slow toe flex then still", "keeps her pelvis planted", "holds"],
        "Keep staring at my pussy while you ache for me.",
        "with pussy dominant and feet still in frame, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "keeps feet pointed down", "keeps her pelvis planted", "long hold"],
        "Tell me you love me my husband. Say it soft.",
        "with the closer framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still with a soft smirk", "keeps her pelvis planted", "maintains the pose", "holds"],
        "Now tell me who owns that cock. Good boy.",
        "with pussy and feet clear, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "tiny ankle tilt then freeze", "keeps her pelvis planted", "holds"],
        "Mm. Mine. Every throb of it is mine today.",
        "with the closer framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "keeps feet pointed down", "keeps her pelvis planted", "holds"],
        "Light grip for me. I want this to burn slow.",
        "with pussy and pointed-down feet in frame, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["brings fingertips briefly onto one sole", "holds the light touch", "keeps her pelvis planted", "holds"],
        "Stop for one breath. Hands still. Eyes on me.",
        "with fingers on one sole, pussy visible, eyes on the lens",
        "hold",
    ),
    (
        "with fingertips on one sole in the closer framing",
        ["slides her hand away", "points both feet down again", "holds still", "keeps her pelvis planted"],
        "Good. You can want me… you just wait for me.",
        "with feet pointed down and pussy clear, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "slow toe clench then release", "keeps her pelvis planted", "holds"],
        "Feel how close you are and hold it for me.",
        "with the closer framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds a long still", "keeps her pelvis planted", "keeps feet pointed down", "holds"],
        "I love watching you suffer so sweetly my husband.",
        "with pussy and feet clear, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still", "tiny weight shift only", "keeps her pelvis planted", "holds"],
        "Ask again softer. I like when you need your wife.",
        "with the closer framing held, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds still with an amused smirk", "keeps her pelvis planted", "holds", "maintains the stare"],
        "Almost. Keep begging with those eyes for me.",
        "with pussy and feet in frame, eyes on the lens",
        "hold",
    ),
    (
        "in the closer pussy-and-feet framing",
        ["holds completely still", "keeps feet pointed down", "keeps her pelvis planted", "freezes"],
        "We still have time. You are not done aching.",
        "with the closer framing locked, eyes on the lens",
        "hold",
    ),
    # --- 36-50: feet become soft destination ---
    (
        "in the closer pussy-and-feet framing, feet pointed down",
        ["holds still as the camera eases back a touch", "keeps feet pointed down so tops stay readable", "keeps her pelvis planted", "holds the eased frame"],
        "Look lower for me. Those feet are waiting too.",
        "with pussy still large and the tops of her pointed-down feet clearer, eyes on the lens",
        "ease",
    ),
    (
        "in a tight mid framing of pussy plus pointed-down feet with tops readable",
        ["holds still", "flexes toes once so the tops catch light", "returns to still", "keeps her pelvis planted"],
        "I got these white tips so they’d look pretty for you.",
        "with tops of feet and pussy clear, eyes on the lens",
        "hold",
    ),
    (
        "in the tight mid framing of pussy and pointed-down feet",
        ["holds still", "keeps both tops of feet visible", "keeps her pelvis planted", "holds"],
        "You are going to finish on me when i say.",
        "with tops of feet and pussy clear, eyes on the lens",
        "hold",
    ),
    (
        "in the tight mid framing of pussy and pointed-down feet",
        ["slightly opens her feet so both tops face the lens more", "holds that angle", "keeps her pelvis planted", "holds"],
        "Not inside me. On my feet. You heard me.",
        "with both tops of her feet angled toward the lens, pussy still visible, eyes on the lens",
        "tops",
    ),
    (
        "with both tops of her feet angled toward the lens and pussy visible",
        ["holds the tops-forward angle completely still", "keeps her pelvis planted", "maintains the pose", "holds"],
        "The tops of my feet. That is your target.",
        "with tops of feet dominant and pussy still in frame, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "tiny toe wiggle then freeze", "keeps her pelvis planted", "holds"],
        "Make them your cum-catcher for your wife tonight.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds a long still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Keep stroking but aim every thought right here.",
        "with tops of feet and pussy in frame, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "keeps her pelvis planted", "maintains tops angle", "holds"],
        "You get my feet today. Be a good boy for me.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still with a smirk", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "That should make you throb even harder my husband.",
        "with tops of feet and pussy visible, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "one slow toe stretch then still", "keeps her pelvis planted", "holds"],
        "Hold that edge. I want a pretty mess for me.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Show me you can wait until i count you down.",
        "with tops of feet and pussy in frame, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds completely still", "keeps her pelvis planted", "maintains the tops angle", "holds"],
        "Eyes on my feet. Hand slow. Breath steady.",
        "with tops of feet dominant, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "tiny toe flex", "keeps her pelvis planted", "holds"],
        "You are so close it shows my sweet husband.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still with a soft smirk", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Good. Stay leaking while you stare at them.",
        "with tops of feet and pussy visible, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds a long planted still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "When i count, you finish on the tops of my feet.",
        "with tops of feet clear and ready, eyes on the lens",
        "hold",
    ),
    # --- 51-60: final soft edge before countdown ---
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Not one second early. You wait for my numbers.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet angled toward the lens, pussy visible",
        ["holds still", "tiny ankle adjust to keep both tops clear", "keeps her pelvis planted", "holds"],
        "I want every drop right on these pretty tops.",
        "with both tops of feet clearly presented, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented toward the lens, pussy visible",
        ["holds completely still", "keeps her pelvis planted", "maintains the presentation", "holds"],
        "Get ready for me. This is your finish line.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds still with a confident smirk", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Stroke with me now. Stay right on the edge.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds still", "keeps her pelvis planted", "maintains tops presentation", "holds"],
        "Make a pretty mess all over your wifes feet.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds still", "soft breath", "keeps her pelvis planted", "holds"],
        "Deep breath my husband. Do not tip over yet.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Aim. Hold it. Give me that desperate face.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds completely still", "keeps her pelvis planted", "maintains presentation", "holds"],
        "I am about to count you down like a good boy.",
        "with tops of feet clear and ready, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds still with a teasing smirk", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "On one you cum on the tops of my feet.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet clearly presented, pussy visible",
        ["holds a locked still for the countdown", "keeps both tops facing the lens", "keeps her pelvis planted", "freezes ready"],
        "Here we go my husband. Eyes on my feet.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    # --- 61-70: countdown with texture ---
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds completely still for the count", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Ten. Slow strokes. Keep it aimed at my feet.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Nine. You are doing so well for me.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Eight… feel it building… dont you dare rush me.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Seven. Look at these pretty feet waiting for you.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Six. Dont you dare finish before i say one.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Five. Half way there. Keep that cock throbbing.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Four. You are so close it hurts dont you.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Three. Aim at the tops of my bare feet.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Two. Hold it. Give it to me on one.",
        "with tops of feet locked in frame, eyes on the lens",
        "hold",
    ),
    (
        "with both tops of her feet locked toward the lens, pussy visible",
        ["holds completely still", "keeps tops facing the lens", "keeps her pelvis planted", "freezes for the release cue"],
        "One. Cum on the tops of my feet now.",
        "with tops of feet locked as the release target, eyes on the lens",
        "hold",
    ),
    # --- 71-76: soft praise / aftercare ---
    (
        "with both tops of her feet locked toward the lens as his finish target, pussy visible",
        ["holds still presenting the tops of her feet", "keeps her pelvis planted", "maintains the angle", "holds"],
        "Thats it. Spill every drop on my feet.",
        "with tops of feet presented for his cum, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet presented, pussy visible",
        ["holds still", "soft satisfied smirk", "keeps tops facing the lens", "keeps her pelvis planted"],
        "Good boy. Look at that mess on your wife.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet presented, pussy visible",
        ["holds still", "tiny proud toe flex", "keeps her pelvis planted", "holds"],
        "You came so hard for me on my pretty feet.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet presented, pussy visible",
        ["holds still", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Such a good husband. That was perfect for me.",
        "with tops of feet presented, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet presented, pussy visible",
        ["holds still with a warm smirk", "keeps tops facing the lens", "keeps her pelvis planted", "holds"],
        "Breathe for me. You earned every second of that.",
        "with tops of feet clear, eyes on the lens",
        "hold",
    ),
    (
        "with tops of her feet presented, pussy visible",
        ["holds the final still presentation", "keeps tops facing the lens", "keeps her pelvis planted", "freezes through the end"],
        "I love you my husband. You cum so pretty for me.",
        "with tops of her feet still presented, eyes on the lens",
        "hold",
    ),
]


def prompt(index: int, opening: str, beats: list[str], line: str, hold: str, mode: str, *, first: bool) -> str:
    shot = f"[Shot {index}]"
    if first:
        picture_line = (
            f"<Picture 1> is the first frame of {shot}, showing <Subject 1> {opening} "
            "(the exact end frame of the previous clip)."
        )
        picture_retention = (
            f"<Picture 1> ({shot} first frame): fully_preserved - opening pose matches the previous end frame.\n"
            "<Picture 4>: partially_preserved - attribute_transfer for feet, French pedicure, and pussy detail only.\n"
            "<Picture 5>: partially_preserved - attribute_transfer for French-pedicure toenails and toe shape only."
        )
        summary = (
            "[keyframe completion + reference generation + audio reference] "
            "One continuous static close shot from the previous end frame."
        )
        begin = (
            f"The shot begins from <Picture 1>: <Subject 1>, {WARDROBE}, {opening}. "
            "The camera holds that same close mid framing for the whole clip — no full-body pull-back. "
            "For about one to two seconds she only breathes and makes a tiny weight shift, then starts the new actions. "
            f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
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
                "[reference generation + audio reference] One continuous shot with a slight slow zoom in."
            )
            begin = (
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, then the camera "
                "eases slightly closer on her pussy and feet and holds. Keep a tight mid framing — not full-body. "
                f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
            )
        elif mode == "ease":
            summary = (
                "[reference generation + audio reference] One continuous shot that eases back just enough to show more of her feet."
            )
            begin = (
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, then the camera "
                "eases back only a little so the tops of her pointed-down feet read clearly while her pussy stays large. "
                "Do not pull back to a full-body wide shot. "
                f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
            )
        elif mode == "tops":
            summary = (
                "[reference generation + audio reference] One continuous shot that presents the tops of her feet."
            )
            begin = (
                f"The shot begins from the previous clip's exact end pose and framing: "
                f"<Subject 1>, {WARDROBE}, {opening}. "
                "For about one to two seconds she only breathes and makes a tiny weight shift, then she "
                "angles both bare feet so the tops face the camera more clearly while her pussy stays visible. "
                "The camera holds a tight mid framing on pussy and feet. "
                f"<Subject 1> remains in {WARDROBE}. Her pussy stays bare and visible."
            )
        else:
            summary = (
                "[reference generation + audio reference] One continuous static close mid shot."
            )
            begin = (
                "The camera holds the same tight mid framing for the whole clip, "
                "keeping her pussy and bare feet in view without pulling back to full-body. "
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
{FACE} In this shot she wears or shows: {WARDROBE}. Her pussy stays bare and visible.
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


HARD_BAN = re.compile(
    r"\b(worthless|cumrag|fucktoy|choke|shove it deep|mommy|torture|cage)\b",
    re.I,
)
RELEASE_RE = re.compile(
    r"\b(cum on|spill every|finish on|on one you cum|cum on the tops)\b",
    re.I,
)
EARLY_RELEASE_OK = re.compile(r"\bif you cum early\b", re.I)
SETUP_OK = re.compile(
    r"\b(when i count|going to finish|target|cum-catcher|finish line|about to count|on one you cum|make a mess)\b",
    re.I,
)
DENIAL_POST = re.compile(r"\b(not yet|dont you dare finish|wait for my|hold it|edge|dont tip|not done aching)\b", re.I)


def audit(shots: list[tuple[str, list[str], str, str, str]]) -> list[str]:
    notes: list[str] = []
    if len(shots) != 66:
        notes.append(f"FAIL count: expected 66 shots, got {len(shots)}")

    lines = [s[2] for s in shots]
    for i, (_, _, line, _, mode) in enumerate(shots):
        n = 11 + i
        words = line.split()
        if not 8 <= len(words) <= 18:
            notes.append(f"FAIL shot {n}: word count {len(words)} :: {line}")
        if mode not in {"hold", "ease", "tops", "zoom_in"}:
            notes.append(f"FAIL shot {n}: bad mode {mode}")
        if HARD_BAN.search(line):
            notes.append(f"FAIL soft-ban language at shot {n}: {line}")

    # Exact duplicate lines
    counts = Counter(lines)
    for line, c in counts.items():
        if c > 1:
            notes.append(f"FAIL duplicate line x{c}: {line}")

    # Near-repetition: same first 4 content words (excluding countdown numbers)
    stems = []
    for i, line in enumerate(lines):
        toks = re.findall(r"[A-Za-z']+", line.lower())
        if toks and toks[0] in {"ten", "nine", "eight", "seven", "six", "five", "four", "three", "two", "one"}:
            continue
        stem = tuple(toks[:4])
        if stem in stems:
            notes.append(f"FAIL repetitive stem at shot {11 + i}: {' '.join(stem)}…")
        stems.append(stem)

    # Countdown 61-70
    expected = ["Ten", "Nine", "Eight", "Seven", "Six", "Five", "Four", "Three", "Two", "One"]
    for offset, word in enumerate(expected):
        line = shots[50 + offset][2]
        if not line.startswith(word):
            notes.append(f"FAIL countdown: shot {61 + offset} should start with {word}, got {line!r}")

    # No full permission before shot 70 (index 59)
    for i, (_, _, line, _, _) in enumerate(shots[:59]):
        n = 11 + i
        if RELEASE_RE.search(line) and not EARLY_RELEASE_OK.search(line) and not SETUP_OK.search(line):
            if line.lower().startswith(("ten.", "nine.", "eight.", "seven.", "six.", "five.", "four.", "three.", "two.")):
                continue
            notes.append(f"FAIL early release language at shot {n}: {line}")

    # After One (index 59), praise only
    for i, (_, _, line, _, _) in enumerate(shots[60:], start=71):
        if DENIAL_POST.search(line):
            notes.append(f"FAIL post-release denial at shot {i}: {line}")

    # Feet destination before countdown
    feet_setup = " ".join(s[2].lower() for s in shots[25:50])
    if "tops of my feet" not in feet_setup:
        notes.append("FAIL: tops-of-feet destination not established before countdown")
    if "cum-catcher" not in feet_setup and "white tips" not in feet_setup:
        notes.append("FAIL: missing soft fetish specificity (cum-catcher or pedicure-for-you)")

    modes = [m for *_, m in shots]
    if "tops" not in modes[:50]:
        notes.append("FAIL: no tops pose mode before countdown")
    if "ease" not in modes[:50]:
        notes.append("FAIL: no ease mode before feet focus")

    if "close" not in shots[0][0] and "pussy" not in shots[0][0]:
        notes.append("FAIL: shot 11 opening should continue close pussy framing from clip 10")

    for i, (_, _, line, _, _) in enumerate(shots[28:], start=39):
        if re.search(r"\binside me\b", line, re.I) and not re.search(r"\bnot inside\b", line, re.I):
            notes.append(f"FAIL shot {i}: offers inside after feet destination locked :: {line}")

    # Ownership / soft markers present somewhere mid-chain
    mid = " ".join(lines[10:35]).lower()
    if "owns" not in mid and "mine" not in mid:
        notes.append("FAIL: mid-chain missing ownership beat")
    if "good boy" not in " ".join(lines).lower():
        notes.append("FAIL: missing good boy somewhere in chain")

    if not any(n.startswith("FAIL") for n in notes):
        notes.append("PASS: flow, logic, consistency, soft register, countdown, low repetition, word counts")
    return notes


def main() -> None:
    if not START.is_file():
        raise SystemExit(f"missing start still: {START}")

    notes = audit(SHOTS)
    AUDIT.write_text(
        "# custom-dialogue 11-end audit (soft rewrite)\n\n" + "\n".join(f"- {n}" for n in notes) + "\n",
        encoding="utf-8",
    )
    print("AUDIT:")
    for n in notes:
        print(f"  {n}")
    if any(n.startswith("FAIL") for n in notes):
        raise SystemExit("audit failed; not writing queue")

    pictures = [
        PRESETS / "Her in daylight - IMG_0976.png",
        PRESETS / "Her alternate angle - IMG_5299.png",
        PRESETS / "Her feet-pussy detail - real pose.png",
        PRESETS / "Her French pedicure tips - IMG_2360.png",
    ]
    if not pictures[3].is_file():
        pictures[3] = PRESETS / "Her French-pedicure tips - IMG_2360.png"
    audio = PRESETS / "Her voice.wav"
    for path in (*pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")

    prompts = []
    for i, (opening, beats, line, hold, mode) in enumerate(SHOTS):
        narrative = 11 + i
        text = prompt(narrative, opening, beats, line, hold, mode, first=(i == 0))
        if any(row.strip() == "---" for row in text.splitlines()):
            raise SystemExit(f"shot {narrative} has ---")
        prompts.append(text)
        print(f"shot {narrative}: {len(line.split())} words | {line}")

    first = 7.2917
    after = 6.375
    total_s = first + after * (len(prompts) - 1)
    payload = {
        "name": f"Custom dialogue 11-end soft rewrite ({len(prompts)} clips, ~{total_s/60:.1f} min, flat sparse)",
        "source": str(START.resolve()),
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
        "sparse_start_percent": 0.0,
        "notes": {
            "narrative_shots": "11-76",
            "register": "soft wife tease",
            "usable_seconds_estimate": round(total_s, 1),
            "ending": "countdown 10-1 then cum on tops of feet with praise",
            "sparse": "flat VSA via GEIRU_SPARSE_START=0",
        },
    }
    OUT.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {OUT}")
    print(f"clips={len(prompts)} est_seconds={total_s:.1f} (~{total_s/60:.2f} min)")


if __name__ == "__main__":
    main()
