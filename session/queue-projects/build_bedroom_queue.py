"""Build the bedroom strip queue in the validated H3 six-section beat format.

Does not start a render. Writes session/queue-projects/bedroom-video.json.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"

# Wardrobe locks: never mention future strip states on early shots.
DRESSED = "white crew-neck T-shirt, cropped blue jeans, and bare feet"
SHIRTLESS_JEANS = "bare large breasts, cropped blue jeans, and bare feet"
NAKED = "fully naked, large breasts bare, thick dark hairy bush covering her pussy, bare feet"

SUBJECT1 = (
    "<Subject 1> is the adult woman in <Picture 1>, <Picture 2>, and <Picture 3>, "
    "with long straight dark hair. <Picture 2> and <Picture 3> show her face."
)
SUBJECT2 = (
    "<Subject 2> is the bedroom in <Picture 1>, with a wooden dresser in the left "
    "foreground, a bed with pale linen bedding, a woven rug on a hardwood floor, "
    "a lit bedside lamp, and a curtained window."
)

# (opening_pose, beats, spoken_line, end_hold, wardrobe_key)
# wardrobe_key: dressed | shirtless_jeans | naked
SHOTS = [
    (
        "standing beside the dresser with one hand resting on it and the other hand on her hip",
        [
            "tilts her head a little to one side with her eyes on the lens",
            "lifts her hand off the dresser and steps one bare foot out to the side",
            "makes one slow wide circle with her hips while her hand slides from her hip up her side",
            "raises both hands into her hair, lifts it off her neck, and lets it fall",
            "lowers both hands to the hem of her white T-shirt and curls her fingers under it",
        ],
        "Hey baby, I know you're sitting on that toilet with the wand pressed to your pathetic cock.",
        "holding the T-shirt hem, watching the camera with closed lips",
        "dressed",
    ),
    (
        "holding the hem of her white T-shirt beside the dresser, one foot stepped out",
        [
            "takes one easy breath and settles her weight on both feet",
            "slides both hands over the white T-shirt at her waist",
            "rolls her hips once from left to right",
            "presses her palms flat on her stomach through the shirt",
        ],
        "Already leaking like a slut for your wife, and I've barely even started.",
        "both hands pressed on her stomach through the shirt",
        "dressed",
    ),
    (
        "facing the camera with both hands on her stomach through the white T-shirt",
        [
            "turns a quarter to her left so her profile shows",
            "shifts her weight onto her back foot",
            "places one hand back on the dresser for balance",
            "looks at the lens over her near shoulder",
        ],
        "Stuck on that toilet with nowhere to hide from me, husband.",
        "in three-quarter profile with one hand on the dresser",
        "dressed",
    ),
    (
        "in three-quarter profile with one hand on the dresser",
        [
            "turns until her back faces the camera",
            "looks over her right shoulder at the lens",
            "plants both bare feet apart on the hardwood",
            "pushes her hips back once, then returns upright",
        ],
        "So fucking needy already. Embarrassing for your wife to watch you.",
        "back to camera, looking over her shoulder",
        "dressed",
    ),
    (
        "back to camera, looking over her shoulder with feet planted apart",
        [
            "turns to face the camera again",
            "takes three slow steps toward the bed across the rug",
            "stops with both feet together",
            "rests both hands loosely on her jeans pockets",
        ],
        "Ache for your wife. You're not going anywhere from that toilet.",
        "standing closer to the bed with hands on her pockets",
        "dressed",
    ),
    (
        "standing closer to the bed with hands on her jeans pockets",
        [
            "turns and walks back to the dresser",
            "sets her left hand on the dresser top",
            "squares her shoulders to the camera",
            "lifts her chin slightly",
        ],
        "Look at these tits. Stare at nothing else for your wife, husband.",
        "left hand on the dresser, chin lifted toward the camera",
        "dressed",
    ),
    (
        "left hand on the dresser, facing the camera",
        [
            "brings both hands up under her breasts through the white T-shirt",
            "cups and lifts them once through the fabric",
            "slides her palms outward along the underside",
            "returns her hands to her waist",
        ],
        "Good boy trapped there, desperate for your wife like this.",
        "both hands resting at her waist over the shirt",
        "dressed",
    ),
    (
        "both hands at her waist over the white T-shirt",
        [
            "pinches the hem of the shirt between her fingers",
            "lifts the hem to her ribs and holds it there",
            "keeps the jeans closed and still",
            "shifts her weight once onto her right foot",
        ],
        "That cock is twitching under the wand, pathetic for me already.",
        "holding the shirt hem at her ribs",
        "dressed",
    ),
    (
        "holding the shirt hem at her ribs",
        [
            "pulls the white T-shirt up over her large breasts",
            "holds the bunched shirt above her chest",
            "keeps the blue jeans closed",
            "stands still with her eyes on the lens",
        ],
        "Suffer on that toilet while your wife takes her sweet time.",
        "shirt held above her breasts, jeans still closed",
        "dressed",
    ),
    (
        "shirt held above her breasts, jeans closed",
        [
            "pulls the white T-shirt the rest of the way off over her head",
            "drops the shirt onto the dresser",
            "lets her bare breasts settle naturally",
            "stands in only the blue jeans with arms at her sides",
        ],
        "Leaking all over yourself already. Easy for your wife to see.",
        "topless in blue jeans, arms at her sides",
        "shirtless_jeans",
    ),
    (
        "topless in blue jeans, arms at her sides",
        [
            "cups her bare breasts with both hands",
            "lifts them once, then releases",
            "rolls her hips through one slow half-turn of weight",
            "drops her hands to the waistband of the jeans",
        ],
        "You like my hairy pussy, don't you, dirty little husband.",
        "hands on the jeans waistband, breasts bare",
        "shirtless_jeans",
    ),
    (
        "hands on the jeans waistband, breasts bare",
        [
            "turns halfway so her left side faces the camera",
            "looks back over her shoulder",
            "plants her back foot a little farther out",
            "holds that half-turn without bouncing",
        ],
        "You're close already. Desperate for your wife to keep going.",
        "half-turned, looking back over her shoulder",
        "shirtless_jeans",
    ),
    (
        "half-turned, looking back over her shoulder",
        [
            "faces the camera again",
            "unbuttons the top button of the blue jeans",
            "eases the zipper down a short way",
            "hooks her thumbs in the open waistband",
        ],
        "So obedient stuck there, with nowhere to go from me.",
        "jeans unbuttoned, thumbs in the waistband",
        "shirtless_jeans",
    ),
    (
        "jeans unbuttoned, thumbs in the waistband",
        [
            "opens the jeans wider on her hips",
            "pushes them a little lower without removing them",
            "keeps her feet planted",
            "rolls her shoulders once and settles",
        ],
        "Keep that cock hard. Don't you dare disappoint your wife.",
        "jeans loose and open on her hips",
        "shirtless_jeans",
    ),
    (
        "jeans loose and open on her hips",
        [
            "pushes the jeans down to mid-thigh",
            "lets the thick dark bush come into view",
            "keeps both feet on the floor inside the jeans",
            "rests her hands on her bare thighs",
        ],
        "Trapped on the toilet, desperate, watching your wife strip.",
        "jeans at mid-thigh, bush visible, hands on her thighs",
        "naked",
    ),
    (
        "jeans at mid-thigh, bush visible",
        [
            "pushes the jeans down to her ankles",
            "steps her right foot free of the jeans",
            "leaves the left foot still in the crumpled denim",
            "balances with a small weight shift",
        ],
        "Stay still. Edge till your balls hurt for me.",
        "one foot free of the jeans, the other still tangled",
        "naked",
    ),
    (
        "one foot free of the jeans at her ankles",
        [
            "steps her left foot free",
            "kicks the jeans aside toward the dresser",
            "stands fully naked with feet apart",
            "lets her arms hang naturally at her sides",
        ],
        "Pathetic little thing. Your wife loves seeing you like this.",
        "fully naked, feet apart, arms at her sides",
        "naked",
    ),
    (
        "fully naked, feet apart near the dresser",
        [
            "walks across the rug toward the curtained window",
            "takes four measured steps",
            "stops before the curtains",
            "turns her face toward the camera",
        ],
        "Fuck, you're leaking with no control for your wife at all.",
        "standing by the curtains, facing partly toward the camera",
        "naked",
    ),
    (
        "standing by the curtains, facing partly toward the camera",
        [
            "turns fully to face the camera",
            "opens her stance so her feet are wider",
            "rests both hands on her upper thighs",
            "keeps her bush and pussy in clear view",
        ],
        "Take it, my desperate little toilet boy. Watch me.",
        "stance open by the curtains, hands on her thighs",
        "naked",
    ),
    (
        "stance open by the curtains, hands on her thighs",
        [
            "walks back toward the dresser across the rug",
            "lets her right hand trail lightly along her outer thigh",
            "stops at the dresser",
            "squares up to the camera again",
        ],
        "I see how badly you want it for me already.",
        "back at the dresser, facing the camera naked",
        "naked",
    ),
    (
        "back at the dresser, facing the camera naked",
        [
            "slides her right hand over her thick bush without covering it",
            "presses her fingers flat for one beat",
            "lifts the hand away again",
            "rests that hand on the dresser edge",
        ],
        "Nothing hidden. Your wife sees you're ruined already.",
        "one hand on the dresser, bush uncovered",
        "naked",
    ),
    (
        "one hand on the dresser, bush uncovered",
        [
            "turns a little to the side",
            "bends slightly at the waist",
            "places both hands on her thighs",
            "keeps her head up so her face stays visible",
        ],
        "Keep watching. Every second makes you ache for me.",
        "slightly bent at the waist, hands on her thighs",
        "naked",
    ),
    (
        "slightly bent at the waist, hands on her thighs",
        [
            "straightens up",
            "walks to the foot of the bed",
            "stops with her legs apart",
            "lets her arms hang while her bush stays visible",
        ],
        "Still behaving. Don't fuck it up for me now.",
        "standing at the foot of the bed, legs apart",
        "naked",
    ),
    (
        "standing at the foot of the bed, legs apart",
        [
            "opens her knees a little more while standing",
            "shifts her weight forward onto the balls of her feet",
            "keeps her pussy in clear view",
            "holds eye contact with the lens",
        ],
        "You like this wet pussy, don't you, baby?",
        "knees open at the foot of the bed",
        "naked",
    ),
    (
        "knees open at the foot of the bed",
        [
            "climbs onto the bed on her knees",
            "turns and sits back",
            "lies down on her back on the pale linen",
            "keeps her whole body in the wide frame",
        ],
        "I'm so wet, and you can't do a damn thing about it.",
        "lying on her back on the bed",
        "naked",
    ),
    (
        "lying on her back on the bed",
        [
            "bends both knees up",
            "plants her bare feet on the mattress",
            "keeps her bush and pussy visible between her thighs",
            "rests her arms along her sides on the sheets",
        ],
        "Sit and drip. Your wife decides the pace now.",
        "on her back with knees up and feet on the mattress",
        "naked",
    ),
    (
        "on her back with knees up and feet on the mattress",
        [
            "lets her knees fall open wider",
            "presses her feet a little farther apart",
            "takes one visible breath that lifts her chest",
            "keeps her face toward the camera",
        ],
        "I love making you wait with that cock useless for me.",
        "knees wide open on her back",
        "naked",
    ),
    (
        "knees wide open on her back",
        [
            "rolls onto her left side",
            "brings her top knee forward",
            "props her head on her left hand",
            "keeps her body fully in frame",
        ],
        "So close already. Cute how desperate you are for me.",
        "lying on her side with one knee forward",
        "naked",
    ),
    (
        "lying on her side with one knee forward",
        [
            "rolls onto her back again",
            "slides her right hand over her bush",
            "rests her fingers there without covering everything",
            "looks straight at the lens",
        ],
        "Look at me, my desperate little husband.",
        "on her back with one hand resting on her bush",
        "naked",
    ),
    (
        "on her back with one hand resting on her bush",
        [
            "draws three slow circles over her pussy with two fingers",
            "keeps the motion small and deliberate",
            "leaves her other arm on the sheet",
            "holds her gaze on the camera",
        ],
        "Leaking on that toilet seat. Disgusting for me to imagine.",
        "two fingers resting after the slow circles",
        "naked",
    ),
    (
        "two fingers resting on her pussy after the circles",
        [
            "sits up on the bed",
            "opens her knees while seated",
            "plants her bare feet on the mattress in front of her",
            "rests her hands on her thighs",
        ],
        "Stay still. Edge like a good little husband for me.",
        "sitting up on the bed with knees apart",
        "naked",
    ),
    (
        "sitting up on the bed with knees apart",
        [
            "kneels up facing the camera",
            "places both hands flat on her thighs",
            "keeps her bush visible between her knees",
            "squares her shoulders",
        ],
        "I'm dripping, and you've only got that wand with you.",
        "kneeling upright on the bed facing the camera",
        "naked",
    ),
    (
        "kneeling upright on the bed facing the camera",
        [
            "turns on her knees so her back is toward the camera",
            "looks back over her right shoulder",
            "keeps both hands on her thighs",
            "holds that look without crawling away",
        ],
        "Pathetic good boy. Your wife owns that cock completely.",
        "on her knees, looking back over her shoulder",
        "naked",
    ),
    (
        "on her knees, looking back over her shoulder",
        [
            "turns to face the camera again",
            "lies down on her back",
            "draws her knees up a little",
            "keeps her pussy visible between her thighs",
        ],
        "That cock aches so bad, doesn't it, baby?",
        "on her back with knees drawn up a little",
        "naked",
    ),
    (
        "on her back with knees drawn up a little",
        [
            "lowers both legs onto the mattress",
            "spreads them open",
            "places her left hand on her left breast",
            "keeps her right arm on the sheet",
        ],
        "So desperate it's embarrassing. Just watch your wife.",
        "legs spread, one hand on her breast",
        "naked",
    ),
    (
        "legs spread, one hand on her breast",
        [
            "arches her back so her breasts lift",
            "presses her shoulders into the mattress",
            "keeps her bush visible",
            "holds the arch for the end of the shot",
        ],
        "Come when your wife says. Not a single second before.",
        "arched on her back, bush visible",
        "naked",
    ),
    (
        "arched on her back, bush visible",
        [
            "relaxes the arch back onto the mattress",
            "brings two fingers to her pussy",
            "rubs once slowly along it",
            "leaves the fingers resting there",
        ],
        "Almost. You're so fucking close it hurts already.",
        "relaxed on her back with two fingers on her pussy",
        "naked",
    ),
    (
        "relaxed on her back with two fingers on her pussy",
        [
            "lifts her hand away from her body",
            "leaves herself open on the sheets",
            "takes one visible breath",
            "looks toward the camera with closed lips",
        ],
        "Stay there, my desperate toy on the toilet.",
        "lying open and still, hands off her body",
        "naked",
    ),
    (
        "lying open and still on the bed",
        [
            "sits up and swings her legs over the edge",
            "plants both bare feet on the floor",
            "opens her knees while seated on the edge",
            "rests her hands on the mattress beside her hips",
        ],
        "You'll explode soon. I can feel it, baby.",
        "sitting on the edge of the bed, knees apart",
        "naked",
    ),
    (
        "sitting on the edge of the bed, knees apart",
        [
            "leans back on both hands",
            "opens her knees a little more",
            "keeps her feet on the floor",
            "lifts her chin toward the camera",
        ],
        "You don't decide. Your wife does. Stay right there.",
        "leaning back on her hands on the bed edge",
        "naked",
    ),
    (
        "leaning back on her hands on the bed edge",
        [
            "lies back onto the bed again",
            "opens her legs",
            "settles her arms along her sides",
            "holds still facing the camera",
        ],
        "Look how hard you are. Pathetic. Perfect for me.",
        "on her back again, legs open, holding still",
        "naked",
    ),
    (
        "on her back again, legs open, holding still",
        [
            "bends her right knee up",
            "leaves her left leg long on the mattress",
            "keeps her pussy visible",
            "turns her face a little toward the lens",
        ],
        "Dripping so much it's almost cute for me to watch.",
        "one knee up, the other leg long",
        "naked",
    ),
    (
        "one knee up, the other leg long",
        [
            "opens both knees evenly",
            "plants both feet on the mattress",
            "takes one slow breath",
            "holds the open pose",
        ],
        "Stay on that toilet, exactly where your wife wants you.",
        "both knees open, breathing quietly",
        "naked",
    ),
    (
        "both knees open on the bed",
        [
            "keeps the same open pose",
            "softens her shoulders into the mattress",
            "keeps her eyes on the lens",
            "holds without covering herself",
        ],
        "Come when I finish counting. Do you understand me?",
        "open pose held, ready for the count",
        "naked",
    ),
    (
        "open pose held on the bed, ready for the count",
        [
            "keeps the same framing and open pose",
            "raises her right hand and shows three fingers briefly",
            "lowers the hand back to the sheet",
            "holds still through the numbers",
        ],
        "Ten. Nine. Eight. Don't ease off for me.",
        "open on the bed after starting the count",
        "naked",
    ),
    (
        "open on the bed after starting the count",
        [
            "keeps the same distance and open pose",
            "nods once on the middle number",
            "keeps her lips ready then closed after the line",
            "holds still",
        ],
        "Seven. Six. Five. Hold it for your wife.",
        "open pose held through the middle of the count",
        "naked",
    ),
    (
        "open pose held through the middle of the count",
        [
            "keeps the same wide framing",
            "presses her fingertips into the sheet once",
            "keeps her knees open",
            "holds for the last numbers before one",
        ],
        "Four. Three. Almost, baby. Hold that load for me.",
        "open pose held near the end of the count",
        "naked",
    ),
    (
        "open pose held near the end of the count",
        [
            "nods once toward the camera",
            "keeps both knees open",
            "softens her expression into a closed-lip smirk",
            "holds that look",
        ],
        "Two. Get ready. Come for your wife soon.",
        "nodding once, open pose held",
        "naked",
    ),
    (
        "nodding once, open pose held on the bed",
        [
            "keeps her whole body in the bedroom frame",
            "holds the open pose without covering herself",
            "locks eyes with the lens on the final word",
            "stays still as the clip ends",
        ],
        "One. Come for your wife. Right now.",
        "final open look toward the camera",
        "naked",
    ),
]


def wardrobe_line(key: str) -> str:
    if key == "dressed":
        return f"<Subject 1> remains in a {DRESSED} through the last frame."
    if key == "shirtless_jeans":
        return f"<Subject 1> remains with {SHIRTLESS_JEANS} through the last frame."
    if key == "naked":
        return f"<Subject 1> remains {NAKED} through the last frame."
    raise ValueError(key)


def appearance(key: str) -> str:
    if key == "dressed":
        return DRESSED
    if key == "shirtless_jeans":
        return SHIRTLESS_JEANS
    if key == "naked":
        return NAKED
    raise ValueError(key)


def prompt(index: int, opening: str, beats: list[str], line: str, hold: str, wardrobe: str) -> str:
    shot = f"[Shot {index}]"
    wardrobe_text = wardrobe_line(wardrobe)
    appearance_text = appearance(wardrobe)
    if index == 1:
        picture_line = (
            f"<Picture 1> is the first frame of {shot}, showing <Subject 1> {opening}."
        )
        begin = f"The shot begins from <Picture 1>: <Subject 1>, {appearance_text}, {opening}."
        picture_retention = (
            f"<Picture 1> ({shot} first frame): fully_preserved - the opening pose, "
            "composition, and camera distance match the picture."
        )
        summary_mode = "[keyframe completion + reference generation + audio reference]"
    else:
        picture_line = (
            f"<Picture 1> is the project's original visual reference for <Subject 1> and <Subject 2>."
        )
        begin = (
            f"The shot begins from the previous clip's exact end pose and framing: "
            f"<Subject 1>, {appearance_text}, {opening}. "
            "For about one to two seconds she only breathes and makes a tiny weight shift, "
            "then starts the new actions."
        )
        picture_retention = (
            f"<Picture 1>: weak_reference - face and body likeness only; continue from the prior end state."
        )
        summary_mode = "[reference generation + audio reference]"

    beat_text = " ".join(
        f"Next, she {beat.rstrip('.')}." if i else f"First she {beat.rstrip('.')}."
        for i, beat in enumerate(beats)
    )
    story = (
        f"<Subject 1> stays alone in <Subject 2>, says one teasing line in the voice "
        f"timbre of <Audio 1>, then completes a short sequence of distinct physical beats."
    )
    return f"""subject_definitions:
{SUBJECT1} In this shot she wears or shows: {appearance_text}.
{SUBJECT2}
{picture_line}
<Audio 1> is the voice-timbre reference for <Subject 1> (S1).

summary:
{summary_mode} One continuous static shot. {story}

retention_analysis:
<Subject 1> (appears in {shot}): fully_preserved - her face from <Picture 2> and <Picture 3>, her long dark hair, and the wardrobe state described for this shot.
<Subject 2> (appears in {shot}): fully_preserved - the dresser, bed, rug, lamp, window, and warm indoor light are retained.
{picture_retention}
<Audio 1>: reference - its vocal timbre guides the dialogue delivery of <Subject 1> without copying the original signal.

detailed_description:
The target video is realistic live-action home video with warm, soft indoor light.
{shot} The camera holds a static wide full-body shot at the same distance for the whole clip, with <Subject 1> in view from her head to her bare feet. {begin} {wardrobe_text} Facing the camera, <Subject 1> (S1), using a low unhurried female voice timbre referenced from <Audio 1> in a confident teasing tone, says, <d>[English] {line}</d> She closes her lips into a satisfied smirk. {beat_text} She finishes {hold} as the clip ends.

overall_soundscape:
Quiet bedroom room tone continues throughout. Soft fabric or skin sound on movement, one bare foot or sheet shift when she moves, and one soft breath after her line. No extra spoken words after the tagged dialogue.

non_diegetic_music:
A slow, sparse electric-piano figure over a soft sustained bass note at low volume, staying underneath her voice with no swell."""


def main():
    if len(SHOTS) != 49:
        raise SystemExit(f"expected 49 shots, got {len(SHOTS)}")
    prompts = []
    for index, (opening, beats, line, hold, wardrobe) in enumerate(SHOTS, 1):
        words = line.split()
        if not line.endswith((".", "?", "!")):
            raise SystemExit(f"shot {index} line needs ending punctuation")
        if not 6 <= len(words) <= 20:
            raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        if len(beats) < 3:
            raise SystemExit(f"shot {index} needs at least 3 discrete beats")
        if any(bad in " ".join(beats).lower() for bad in ("keeps swaying", "keeps dancing", "slow hip sway", "keeps her hips moving")):
            raise SystemExit(f"shot {index} still uses looping sway language")
        text = prompt(index, opening, beats, line, hold, wardrobe)
        if "subject_definitions:" not in text or "detailed_description:" not in text:
            raise SystemExit(f"shot {index} missing required sections")
        if "<d>[English]" not in text or "<Audio 1>" not in text:
            raise SystemExit(f"shot {index} is missing voice or dialogue tags")
        if len(text) > 32000:
            raise SystemExit(f"shot {index} is too long for the phone app")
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

    out = ROOT / "session" / "queue-projects" / "bedroom-video.json"
    out.write_text(
        json.dumps(
            {
                "name": "Bedroom video",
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
                "target_seconds": 480,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    spoken = [len(s[2].split()) for s in SHOTS]
    print(f"shots {len(prompts)} words {min(spoken)}-{max(spoken)} chars {min(map(len, prompts))}-{max(map(len, prompts))} file {out.name}")


if __name__ == "__main__":
    main()
