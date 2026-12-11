"""Build the woods queue for review. This file does not start a render."""
import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
NAILS = ("Every fingernail and every toenail has a fresh French manicure and French pedicure: "
         "a pale pink nail bed with a crisp bright white tip.")
CAM = ("The camera holds a static wide shot at eye level, so her head, torso, pussy, "
       "legs, and feet stay in frame and the framing does not change.")
VOICE = ("Only the woman speaks. Her husband is the off-camera listener. "
         "<Audio 1> is the voice-timbre reference for her speaking voice (S1).")
SAY = "She (S1) holds a commanding stare into the lens and says in a low, rough voice"

# action, spoken line, pose she holds after the line
SHOTS = [
("She is alone and completely nude, already in a deep squat in a quiet woods, knees wide, hands on her thighs, chin lifted.",
 "My husband, get that cock out. Hold it. You do not stroke until I let you, good boy.",
 "holds the squat"),
("She rolls her shoulders and slides both hands from her knees up to her hips, still squatting, completely nude, knees wide.",
 "Eyes on my naked body. That cock stays in your fist. No stroking. I did not say you could.",
 "holds her hands on her hips"),
("Her hands glide up her bare stomach to the underside of her breasts. She stays completely nude in the squat, knees apart, pussy visible.",
 "Watch my hands on my tits. One slow stroke, then stop. I own every inch of that cock.",
 "holds her hands under her breasts"),
("She cups both breasts and squeezes them slowly while she stays in the wide squat, completely nude. Her pussy stays visible between her knees.",
 "Stroke from the base to the leaking tip. Slow. Stare at my tits and my wet pussy, good boy.",
 "holds the squeeze"),
("Her thumbs circle her nipples. She stays completely nude, squatting, whole body in frame.",
 "Match my thumbs on your cock. Do not speed up. You move only when I move, my husband.",
 "keeps her thumbs on her nipples"),
("She lifts her breasts a little and lets them settle, still squatting, completely nude, knees wide.",
 "Look at these tits and this pussy. Keep that stroke filthy and slow. You cum only when I say.",
 "holds still"),
("One hand stays on her breast. The other slides down her belly toward her pussy. She stays completely nude in the same squat.",
 "Follow my hand down to my cunt. Slow strokes. You stop the second my hand stops, good boy.",
 "stops her lower hand just above her pussy"),
("Her lower hand rests on her pussy without rubbing yet. She stays completely nude, knees wide.",
 "My hand is on my pussy. Hold still. Look at it. Do not stroke that cock, my husband.",
 "holds her hand still"),
("Two fingers rub slowly along the outside of her pussy. She stays in the squat, completely nude, facing the camera.",
 "Now you stroke. Same speed as my fingers on this wet pussy. No faster. Obey me, good boy.",
 "keeps that slow rub"),
("She rubs small circles over her pussy with two fingers. Her other arm rests on her knee. She stays completely nude.",
 "Little circles on my wet pussy. Slow strokes on your cock. You rush, and you stop. Understood, my husband?",
 "keeps the circles"),
("She spreads her pussy a little with two fingers so it is easy to see, still in the wide squat, completely nude.",
 "Look at my pussy spread open. Keep stroking. Eyes here. You do not get to cum yet, my husband.",
 "holds it spread"),
("Her fingers rub her clit in small circles while her other hand squeezes one breast. She stays completely nude, knees wide.",
 "Rub the head, then down the shaft. My fingers are on my clit. Follow that rhythm, good boy.",
 "keeps both hands moving slowly"),
("Her hips rock once, gently, in the squat, while her fingers keep rubbing her pussy. She stays completely nude.",
 "Rock with me. Same pace. Do not cum. I am not done using that cock, my husband.",
 "settles back into the squat"),
("Both hands rise and push her breasts together. Her knees stay apart so her pussy remains visible. She stays completely nude.",
 "Eyes on my tits. Keep that cock stroking. Slow. You stroke for your wife's wet cunt, good boy.",
 "holds her breasts together"),
("She pinches both nipples, then lets them go. She stays completely nude in the same squat.",
 "Soften your grip when I let go. Long slow strokes. That cock follows my hands, my husband.",
 "rests her hands on her chest"),
("She spits onto her fingers, then rubs that wet hand over her pussy. She stays completely nude in the squat.",
 "I spit on my pussy. You spit in your hand. Stroke that slippery cock slow, good boy.",
 "keeps the wet rub"),
("Two fingers slide up and down along her pussy. She looks straight into the lens, completely nude.",
 "Pretend these wet fingers are your cock sliding in my pussy. Same speed. Look at it, my husband.",
 "keeps the slow slide"),
("She rubs a little faster for a moment, then slows her hand on her pussy. She stays completely nude in the squat.",
 "Faster with me. Now slow it down. Edge that cock. You do not cum until I allow it.",
 "stays on the slow rub"),
("Both hands leave her pussy and rest open on her knees. She stays in the squat, completely nude, knees wide.",
 "Hands off your cock. Just hold it. Watch my pussy. Sit there and ache for me, my husband.",
 "holds still"),
("She gives a cool, commanding look, still squatting, completely nude, knees wide, pussy visible.",
 "Good boy. I am going to sit. Keep holding it. You stroke again only when I say so.",
 "holds the squat"),
("She lowers from the squat until she is sitting on the ground, legs coming forward, still completely nude.",
 "Down with me. One slow stroke, then hold. Watch my tits and my wet pussy come down.",
 "stays seated"),
("She leans back on her hands, legs extended toward the camera, thighs parted so her pussy stays visible. She stays completely nude.",
 "Legs open. Look at my pussy and my feet. Hold that cock still. I decide, good boy.",
 "stays leaned back"),
("She lifts one foot and turns the sole toward the lens. Her torso, pussy, and face stay in the same wide frame. She stays completely nude.",
 "This sole is for you. One slow stroke, then stop. You cum on my feet only when I allow it.",
 "holds the foot up"),
("She turns both soles toward the camera, legs extended, still leaning back, completely nude. Her pussy stays visible between her thighs.",
 "Both soles. Eyes on them and on my pussy. Stroke slow. Do not speed up, my husband.",
 "holds both soles toward the lens"),
("She points her toes hard, then relaxes them open. Soles stay visible, her pussy stays visible, and she stays completely nude.",
 "Toes pointed, then open. Match that with your hand. Tight, then loose. Stay slow for me, good boy.",
 "holds her toes relaxed"),
("She spreads her toes wide, then closes them. Her nude body from head to feet stays in frame.",
 "Watch my toes spread for you. Stroke while they open. Stop dead when they close. Obey me, my husband.",
 "holds her toes closed"),
("She curls her toes tight so the soles wrinkle toward the lens, then releases them. She stays completely nude.",
 "See my soles wrinkle for you. Stroke through it, then stop. You ache for these dirty feet, my husband.",
 "holds her toes released"),
("She lifts one foot higher, sole toward the lens, while her other leg stays extended. She stays completely nude, torso and pussy still in frame.",
 "This sole is yours. Slow strokes. Keep my pussy in your eyes too. Do not cum, good boy.",
 "holds that foot up"),
("She switches feet, turning the other sole toward the lens, and rests the first foot beside it. Her whole nude body stays in frame.",
 "Other sole now. Same slow stroke. You worship both of my feet, and you do not cum, my husband.",
 "holds the second sole toward the lens"),
("She puts both feet together, soles toward the lens, toes up. She stays leaned back, completely nude, thighs apart, pussy visible.",
 "Both feet together. Stroke for my toes. That precum belongs on them. Hold the rest, good boy.",
 "holds both feet together"),
("She spits onto one sole, then rubs it in with her fingers. She stays completely nude, pussy and face in frame.",
 "I spit on my sole. Stroke while I rub it in. Same filthy pace. Do not finish, my husband.",
 "keeps rubbing the sole"),
("Her fingers trace that sole from the heel up to the toes. She stays completely nude, whole body in frame.",
 "From the heel to the toes. Your fist follows my fingers all the way up the sole. Then you stop. Good boy.",
 "holds her fingers at her toes"),
("She taps each toe on one foot with a fingertip, one toe after another. She stays completely nude.",
 "One tap, one short stroke. All five toes. Then you hold still and squeeze the base, my husband.",
 "holds her fingertip on the last toe"),
("She taps each toe on the other foot the same way. Her body, pussy, and both feet stay in frame. She stays completely nude.",
 "Other foot now. Same filthy rule. Tap, stroke, stop. These toes own your cock, good boy.",
 "holds her fingertip on the last toe"),
("She scrunches all ten toes and releases them, then does it once more. Soles face the lens. She stays completely nude.",
 "Scrunch those toes with me. Stroke while they curl. Freeze when they open. Do not cheat it, my husband.",
 "holds her toes open"),
("She holds both soles still, toes soft, and looks into the lens. Her nude body and pussy stay in the wide frame.",
 "Soles still. Hands off if you are close. Just look. You do not cum yet, good boy.",
 "holds both soles still"),
("Both feet flex gently, soles toward the lens. She stays seated and completely nude, thighs apart.",
 "Flex. Stroke on the flex. Stop when I relax. My wet pussy stays in your view, my husband.",
 "holds her feet flexed"),
("She crosses one ankle over the other. Both soles stay partly visible, her thighs stay open, and she stays completely nude.",
 "Ankles crossed. Slow that filthy hand. Look between my thighs at my pussy. You wait for my soles, good boy.",
 "holds the cross"),
("She uncrosses her ankles and turns both soles square toward the lens again. Her whole nude body stays in frame.",
 "Soles square to you again. Back to those slow strokes. Eyes on my feet and on my wet cunt.",
 "holds both soles square"),
("She points both feet so the soles stretch. Her pussy stays visible between her thighs. She stays completely nude.",
 "Point them hard. Long strokes while my soles stretch. You are getting close. Do not dare finish.",
 "holds both feet pointed"),
("She flexes both feet hard, soles flat toward the lens, toes pulled back. She stays completely nude.",
 "Toes pulled back. Grip the head of that cock. Slow. I want it throbbing for my soles, my husband.",
 "holds the flex"),
("Her toes wiggle quickly, then stop. Her nude body remains fully in frame.",
 "When my toes wiggle, you stroke. When they stop, you freeze. You move only for my toes, good boy.",
 "holds her toes still"),
("She holds both soles up and still, looking into the lens. She stays completely nude, pussy visible.",
 "Hold it. Look at my soles. Imagine your cum striped across them. You do not shoot yet.",
 "holds both soles up"),
("She stays still, soles toward the lens, toes relaxed, pussy visible, completely nude.",
 "Hands off your cock. Let it twitch. Stare at my feet and my wet pussy, my husband.",
 "holds still"),
("She wiggles her toes once, then holds them still. She stays completely nude, whole body in frame.",
 "One wiggle. One stroke. Then lock your hand at the base. Good boy. You are so close it hurts.",
 "holds her toes still"),
("Her fingers walk from the heel of one sole up toward the toes. She stays completely nude.",
 "Follow my fingers up this sole. Stroke with each step. Stop at the toes. Now, my husband.",
 "holds her fingers on her toes"),
("She presses her thumb into the arch of that foot and rubs a slow circle. Her other foot stays up, sole visible. She stays completely nude.",
 "My thumb works the arch. Tight circles on the head of your cock. Same slow speed. Do not cum, good boy.",
 "keeps the slow circle on her arch"),
("Both feet give small slow bounces, soles toward the lens. Her torso and pussy stay in the wide frame. She stays completely nude.",
 "Bounce with my feet. Short nasty strokes. You are leaking all over your fist for these soles, my husband.",
 "holds her feet up"),
("She holds one sole squarely toward the lens. Her other knee stays bent and open so her pussy remains visible. She stays completely nude.",
 "This sole, and my pussy beside it. Stroke slow. Your cum goes on the sole when I say.",
 "holds that sole toward the lens"),
("She brings the other sole beside the first, both feet up, knees bent and apart. Her face, tits, pussy, and feet are all in frame. She stays completely nude.",
 "Both feet up. Face, tits, pussy, soles. Stroke for all of it. Take me in, good boy.",
 "holds both feet up"),
("She spreads all ten toes wide and holds them open. She stays completely nude.",
 "Toes spread wide. Stroke between the beats. You are going to paint these dirty soles, my husband.",
 "holds her toes spread"),
("She curls her toes in, as if they are gripping. Soles stay toward the lens. She stays completely nude.",
 "My toes grip. Your fist grips. Slow. Edge it. I am not ready for your cum yet.",
 "holds her toes curled"),
("Her feet stay up and her toes relax. She looks into the lens, completely nude, pussy still visible.",
 "Relax. Hands off. Breathe. Look at me. You cum only when your wife allows it, good boy.",
 "holds her toes relaxed"),
("She goes still and her toes stop moving. She stays completely nude, soles toward the lens.",
 "Stay still. No stroking at all. Feel how badly you need my feet. Good boy. You wait for me.",
 "holds completely still"),
("Both soles stay steady, facing the lens. She gives a small nod. She stays completely nude, pussy visible.",
 "Nod with me. Two slow strokes, then hold the base hard. You are mine, my husband.",
 "holds the nod"),
("Her toes wiggle slowly while both soles face the lens. Her whole nude body stays in frame.",
 "Slow wiggles from my toes. Slow strokes from you. Match every single toe. Do not rush that cum, good boy.",
 "holds her toes still"),
("She holds both soles toward the lens and spreads her toes a little. She stays completely nude, pussy visible.",
 "Spread. This is where your cum goes. Get to the edge. Do not shoot until I give it.",
 "holds her toes spread"),
("She drags two fingers from her pussy onto one sole and leaves them there. She stays completely nude, whole body in frame.",
 "My wet pussy is smeared on my sole. Stroke for it. Think about shooting right there. Not yet, good boy.",
 "holds her fingers on that sole"),
("She turns that sole fully toward the lens, thighs still apart, completely nude, pussy visible.",
 "Faster strokes now. My sole is ready for your cum. Stay on the edge. Not yet, my husband.",
 "holds the sole toward the lens"),
("She holds both soles up and gives a small commanding nod. She stays completely nude, thighs apart.",
 "Now. Cum on my soles. Both of them. Give it to your wife, my husband. Good boy.",
 "holds both soles up"),
("She keeps both soles toward the lens, toes spread, still completely nude, pussy visible, whole body in the same wide frame.",
 "All of that cum on my feet. Look me in the eye while you finish. Good boy. My husband.",
 "holds the pose"),
]


def prompt(action, line, hold):
    nails = NAILS
    if any(word in action.lower() for word in ("toe", "sole", "foot", "feet")):
        nails += " The white tips on her toenails stay clearly visible."
    return (f"{action} {nails} {CAM} {VOICE} {SAY}, <d>[English] {line}</d> "
            f"She closes her lips and {hold}.")


def main():
    if len(SHOTS) != 61:
        raise SystemExit(f"expected 61 shots, got {len(SHOTS)}")
    prompts = []
    for index, (action, line, hold) in enumerate(SHOTS, 1):
        words = line.split()
        if not line.endswith((".", "?", "!")):
            raise SystemExit(f"shot {index} line needs ending punctuation")
        if not 12 <= len(words) <= 32:
            raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        text = prompt(action, line, hold)
        if "\n---" in text or text.startswith("---"):
            raise SystemExit(f"shot {index} contains a separator")
        for banned in ("subject_definitions", "retention_analysis", "detailed_description",
                       "overall_soundscape", "non_diegetic_music"):
            if banned in text:
                raise SystemExit(f"shot {index} contains {banned}")
        if "<Audio 1>" not in text or "<d>[English]" not in text:
            raise SystemExit(f"shot {index} is missing the voice or dialogue tag")
        prompts.append(text)
    start = PRESETS / "Her seated portrait - IMG_3517.png"
    pictures = [PRESETS / "Her in daylight - IMG_0976.png", PRESETS / "Her alternate angle - IMG_5299.png"]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path.name}")
    data = {
        "name": "Woods video",
        "source": str(start.resolve()),
        "references": {
            "subject": "her",
            "pictures": [str(path.resolve()) for path in pictures],
            "picture_roles": ["her", "her"],
            "videos": [],
            "audios": [str(audio.resolve())],
        },
        "prompts": prompts,
        "frames": 277,
        "audio_mode": "generated",
        "model": "triprism_w6a8",
        "target_seconds": 600,
    }
    out = Path(__file__).with_name("woods-video.json")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"shots {len(prompts)} words {min(len(s[1].split()) for s in SHOTS)}-{max(len(s[1].split()) for s in SHOTS)} file {out.name}")


if __name__ == "__main__":
    main()
