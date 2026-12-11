"""Build the foot-fetish queue. This file does not start a render."""
import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
VOICE = ("Only the woman speaks. Her husband is the off-camera listener. "
         "<Audio 1> is the voice-timbre reference for her speaking voice (S1).")
SAY = "She (S1) looks down from her seat and says in a low, filthy voice"
CAM = ("The camera sits at the side of the bed, a little below her hips, far enough back that her whole body fits in the frame. "
       "She is seated on the edge. Her pussy stays visible off the edge. "
       "Her feet are down by the floor, the same size as her legs, and they do not reach toward the camera. "
       "The tops of her feet show from this side angle. Her soles face the floor or the ceiling, never the camera. "
       "Her toenails have a pale pink bed and a white tip at this same distance. "
       "The camera does not move closer. Only she is in the room. She stays seated through the last frame. "
       "She does not act out the words with her hands, and nothing is held up to the camera.")

# action, spoken line, pose she holds
SHOTS = [
("She sits naked on the edge of a bed, both feet extended so the tops face the low camera, her pussy off the edge.",
 "Look at all of me. My feet are out and my pussy is right here. Keep that hand moving, nice and easy.",
 "holds both feet extended"),
("She points both feet and holds the point, tops toward the camera, still seated.",
 "Point your eyes at these toes. I want you desperate for my feet and my cunt. Stay with me.",
 "holds the point"),
("She keeps both feet pointed, toes long, pussy still off the edge.",
 "See the tops of my feet. Pretty toes, and my pussy is dripping over the edge. Do not look away.",
 "holds the long point"),
("She crosses her ankles. The tops of both feet still face the camera.",
 "I crossed my ankles so you can stare at both tops. My cunt is still on display. Keep going.",
 "holds the crossed ankles"),
("She uncrosses her ankles and sets both feet side by side, tops up.",
 "Uncrossed. Both feet toward you, tops up. Look how wet I am sitting here. Nice and steady.",
 "holds both feet side by side"),
("She lifts her left foot a little, the top toward the camera, and leaves the right foot extended.",
 "This foot is the one you want. Look at the top, then at my pussy. Stay on that pace for me.",
 "holds the left foot lifted"),
("She brings both feet down to the floor and the camera moves to the side of the bed, her whole body in frame.",
 "I put my feet down. You can see all of me now, feet and pussy. Keep that hand moving.",
 "holds both feet on the floor"),
("She keeps both feet flat on the floor, knees apart, seen from the side.",
 "Feet on the floor. Look at the tops from over here, and look at my cunt. Nice and easy.",
 "holds her feet flat"),
("She crosses her ankles on the floor.",
 "Ankles crossed down here. Different view, same wet pussy. Stay with me and do not rush.",
 "holds her ankles crossed on the floor"),
("She uncrosses and points her left foot along the floor so the top shows.",
 "One foot pointed along the floor. You see the top, not up in your face. Keep that pace.",
 "holds the left foot pointed along the floor"),
("She points the right foot along the floor and relaxes the left.",
 "Now the other foot, still down there. Pretty toes, and my pussy is on the edge. Stay steady.",
 "holds the right foot pointed along the floor"),
("She rests her left ankle on her right knee. The sole faces the ceiling.",
 "This one is up on my knee. You get the top of the foot from the side. My cunt is still open.",
 "holds her left ankle on her knee"),
("She switches, right ankle on her left knee, sole toward the ceiling.",
 "Other foot on the knee now. Same idea, new foot. Look how wet I am. Do not look away.",
 "holds her right ankle on her knee"),
("She sets both feet back on the floor and opens her knees.",
 "Both feet down again. Knees open so you see my pussy and my feet together. Keep going.",
 "holds both feet down and knees open"),
("She drags the top of her right foot slowly up her left shin.",
 "I am rubbing this foot up my leg. Watch the top slide. My cunt is dripping. Nice and steady.",
 "holds the right foot on her shin"),
("She switches and drags the left foot up her right shin.",
 "Other foot now, slow up the shin. You like that. Stay on your hand and watch my pussy too.",
 "holds the left foot on her shin"),
("She sets both feet on the floor and turns them outward.",
 "Feet turned out on the floor. Tops toward the side, soles on the ground. I am throbbing. Stay with me.",
 "holds her feet turned out"),
("She turns both feet back so they are parallel on the floor.",
 "Feet straight again. I want you desperate for these and for my cunt. Do not come yet.",
 "holds her feet parallel"),
("She lifts both heels and leaves her toes on the floor.",
 "Heels up, toes on the floor. A little arch, still down here. Look at my wet pussy. Keep that pace.",
 "holds her heels up"),
("She lowers both heels back to the floor.",
 "Heels down. Pretty feet just sitting there while my cunt aches. You are doing so well.",
 "holds her heels down"),
("She crosses one leg so that foot hangs beside the bed, sole toward the bed.",
 "One leg crossed, foot hanging by the bed. You see the top from the side. Stay with me.",
 "holds one foot hanging beside the bed"),
("She uncrosses and lets both feet hang down off the edge, not out toward the camera.",
 "Both feet dangling off the edge, not in your face. My pussy is right above them. Keep going.",
 "holds both feet hanging down"),
("She points the hanging feet a little. They still hang down.",
 "A little point while they hang. Toes pretty, cunt soaked. Do not rush. Eyes on all of me.",
 "holds the hanging point"),
("She flexes the hanging feet so the tops face the side.",
 "I flexed them. Tops catch the light, feet still hanging down. Look at my pussy. Nice and easy.",
 "holds the hanging flex"),
("She rests one hanging foot on the other. Both still hang down.",
 "One foot resting on the other, down by the floor. Stacked tops. I am so wet. Stay steady.",
 "holds the hanging feet stacked"),
("She plants both feet and brings her knees together.",
 "Knees together, feet together. A quieter pose, and my pussy is still peeking. Keep that hand moving.",
 "holds her knees together"),
("She opens her knees wide and keeps both feet planted.",
 "Knees wide. Feet stay planted. You get my cunt wide open and my feet beside me. Do not look away.",
 "holds her knees wide"),
("She slides her right foot forward on the floor.",
 "I slid one foot forward. Longer line of the top. My pussy is throbbing. Stay with me.",
 "holds the right foot forward"),
("She slides that foot back beside the other.",
 "Brought it back. Both feet even again. You are getting desperate and I like it. Keep going.",
 "holds both feet even"),
("She rolls her right ankle in a slow circle. The foot stays on the floor.",
 "Watch this ankle roll. Slow circle, foot stays down. Look at my cunt while it moves. Nice and steady.",
 "holds the right ankle roll"),
("She rolls her left ankle the same way. The foot stays on the floor.",
 "Other ankle. Same slow circle. I want you aching over my feet and my pussy. Do not come.",
 "holds the left ankle roll"),
("She tucks her left foot behind her right ankle.",
 "One foot tucked behind the other. A new shape, still down here. My cunt is a mess. Stay with me.",
 "holds one foot tucked behind"),
("She sets both feet flat, then lifts only the toes of the left foot. The heel stays down.",
 "Just the toes of this foot, a little lift. Heel stays down. Eyes on my pussy too. Keep that pace.",
 "holds the left toes lifted"),
("She lowers those toes and lifts only the toes of the right foot.",
 "Other toes now. Small move, not in your face. I am soaked and you look so good. Stay steady.",
 "holds the right toes lifted"),
("She sets her left foot on the bed beside her hip, sole down on the mattress.",
 "This foot is on the bed beside me. You see the top lying there. My pussy is wide open. Do not look away.",
 "holds her left foot on the bed"),
("She puts the left foot back on the floor and sets the right foot on the bed.",
 "Switched feet. The other top is on the bed now. Keep stroking and watch how wet I am.",
 "holds her right foot on the bed"),
("She puts both feet on the floor and leans back onto her hands.",
 "I leaned back. Whole body open, feet still on the floor. You are doing so well. Nice and easy.",
 "holds the lean back"),
("She sits up straight. Both feet stay flat on the floor.",
 "Sitting up. Feet flat, cunt on the edge, all of me for you. Stay on that pace.",
 "holds the upright seat"),
("She crosses her ankles on the floor again.",
 "Ankles crossed once more, still on the floor. I like you this desperate. Keep that hand moving.",
 "holds the crossed ankles again"),
("She uncrosses and sets her feet wider than her knees.",
 "Feet wider than my knees. You can see everything from over here. Do not speed up. Stay with me.",
 "holds her feet wide"),
("She draws both feet back under her knees.",
 "Feet back under me. Closer to the bed, not to you. My pussy is throbbing. Hold that pace.",
 "holds her feet under her"),
("She stretches both legs along the side of the bed. Her feet point away from the camera.",
 "Legs long beside the bed. Feet point away, tops up. Look at my cunt. You are so close to the count.",
 "holds her legs long beside the bed"),
("She bends her knees and plants both feet on the floor again.",
 "Knees bent, feet planted. Back to this view. Do not come. I still have the numbers for you.",
 "holds both feet planted"),
("She sets one foot against the opposite knee. The sole faces the ceiling.",
 "Foot against my knee again. The top shows from the side. My cunt is dripping. Keep going.",
 "holds one foot against her knee"),
("She stays seated, one foot against her knee, and starts the count.",
 "Ten. Nine. Eight. Feet down, pussy open, eyes on all of me. Keep that hand going.",
 "holds the count"),
("She keeps counting from the same side view, feet still down.",
 "Seven. Six. Five. Stay with me. You look so good right there. Almost, my husband.",
 "holds the count"),
("She stays at the same distance and keeps the numbers going.",
 "Four. Three. Look at my feet down there and at my pussy. Do not look away.",
 "holds the count"),
("She nods once without moving her feet toward the camera.",
 "Two. One more breath. Keep that pace. I want to see you finish while you watch me.",
 "holds the nod and the count"),
("She finishes the count, whole body in frame, feet still down.",
 "One. Come for me. Right now. Eyes on my feet and my pussy. That is it.",
 "holds the last look"),

]


def prompt(action, line, hold):
    return (f"{action} {CAM} {VOICE} {SAY}, <d>[English] {line}</d> "
            f"She closes her lips and {hold}. "
            f"She is still seated on the edge when the shot ends. Her whole body is in the frame. "
            f"Her feet stay down at the size of her legs, and her soles do not face the camera.")


def main():
    if len(SHOTS) != 49:
        raise SystemExit(f"expected 49 shots, got {len(SHOTS)}")
    prompts = []
    for index, (action, line, hold) in enumerate(SHOTS, 1):
        words = line.split()
        if not line.endswith((".", "?", "!")):
            raise SystemExit(f"shot {index} line needs ending punctuation")
        if not 12 <= len(words) <= 24:
            raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        text = prompt(action, line, hold)
        if "\n---" in text or text.startswith("---"):
            raise SystemExit(f"shot {index} contains a separator")
        if "<Audio 1>" not in text or "<d>[English]" not in text:
            raise SystemExit(f"shot {index} is missing the voice or dialogue tag")
        if "fingernail" in text.lower() or "close-up" in text.lower() or "into the lens" in text.lower():
            raise SystemExit(f"shot {index} pulls the camera in")
        prompts.append(text)
    start = PRESETS / "Her seated portrait - IMG_3517.png"
    pictures = [PRESETS / "Her in daylight - IMG_0976.png", PRESETS / "Her alternate angle - IMG_5299.png"]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")
    out = ROOT / "session" / "queue-projects" / "foot-video.json"
    out.write_text(json.dumps({
        "name": "Foot video",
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
    }, indent=2), encoding="utf-8")
    spoken = [len(line.split()) for _, line, _ in SHOTS]
    print(f"shots {len(prompts)} words {min(spoken)}-{max(spoken)} file {out.name}")


if __name__ == "__main__":
    main()
