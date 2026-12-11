"""Build the rough tile-floor queue for review. This file does not start a render."""
import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
VOICE = ("Only the woman speaks. Her husband is the off-camera listener. "
         "<Audio 1> is the voice-timbre reference for her speaking voice (S1).")
SAY = "She (S1) stays upright at the wide distance and says in a low, steady voice"
CAM = ("The room is an empty room with a large pale tile floor and plain walls. "
       "The camera stays locked at a wide static distance for the entire shot, including the last frame. "
       "Her whole body and the kneeling man both remain visible from head to knee. "
       "She does not bend toward the camera. Her hands stay on the kneeling man. "
       "The camera does not move closer, and nothing is held up to the camera.")

# action, spoken line, pose she holds
SHOTS = [
("She stands naked over a naked adult man kneeling on a tile floor. A black strap-on harness is already buckled on her. She looks toward the camera and stays standing at that same wide distance until the shot ends.",
 "Keep that hand moving. I am going to be rough with him. You are going to watch all of it.",
 "holds the wide standing pose, hands at her sides, until the final frame"),
("She sets one hand on the man's head and shows the camera his shoulder with her other hand.",
 "Two taps on my leg and I stop. Short of that, he takes what I give him. Stay with me.",
 "holds her hand on his head"),
("She slaps his face, hard, and stays upright at the wide distance.",
 "Look at that. He takes a slap because I want him to. Keep your hand nice and steady.",
 "holds her hand back for another slap"),
("She slaps his face again. His head turns. She does not soften it. She stays upright.",
 "Again. I like the sound of it. You look good watching this. Do not look away.",
 "holds the follow-through of the slap"),
("She spits in his open mouth and watches it land, then stays upright at the wide distance.",
 "Open. Swallow what I give you. Eyes up here, my husband. That hand stays moving.",
 "holds his jaw open"),
("She taps his chin until he swallows, then stays upright at the wide distance with a cold little smile.",
 "Good. He swallowed. You are doing so well just staying on your hand for me.",
 "holds the smile and the eye contact"),
("She slaps his cock. He jerks. She watches the camera, not him.",
 "Stay hard. That slap was mine. Keep stroking, nice and easy, and watch his cock.",
 "holds her hand above his cock"),
("She slaps his balls and leaves her hand there, eyes on the camera.",
 "He can take that too. Look how he shakes. I want you to see every bit of it.",
 "holds her hand on his balls"),
("She squeezes his balls in one hand and stares toward the camera from the same wide view. She does not ease the grip.",
 "Pathetic and still hard. That is what I like. Keep that pace. Do not rush.",
 "holds the squeeze"),
("She lets go and watches him shake, then looks back toward the camera from the same wide view.",
 "Look at him. He is a mess already and I have barely started. Stay with me.",
 "holds still over him"),
("She grabs his hair and tilts his head back so his mouth is aimed up at her.",
 "Head back. Mouth open. You keep that hand moving while I use him.",
 "holds his hair and his head back"),
("She looks down at his open mouth, and stays upright, and shifts her stance.",
 "Watch this. I am going to piss in his mouth. Do not look away from me.",
 "holds his head back"),
("She pisses on his face. The stream hits his cheek and his open mouth. She stays upright at the wide distance.",
 "There. All over his face. Keep going for me. I want you to see it hit him.",
 "holds the stream on his face"),
("She aims into his mouth and keeps pissing. He stays kneeling with his head back.",
 "In his mouth. Swallow it. You are doing so good watching this for me.",
 "holds the stream in his mouth"),
("She keeps pissing while he swallows and coughs. She stays upright.",
 "Do not close. Take the rest. Look at me, my husband. That hand stays steady.",
 "holds his mouth open under the stream"),
("She moves the stream down his chest. Piss runs over his stomach. She stays upright at the wide distance.",
 "Down his chest now. I like him soaked. Keep that hand moving, nice and easy.",
 "holds the stream on his chest"),
("She pisses over his cock and balls. He stays kneeling in it. She stays upright.",
 "All over his cock. He is going to stay hard in it. You stay with me.",
 "holds the stream on his cock"),
("The stream finishes. He is soaked. She stays upright at the wide distance and does not let him wipe his face.",
 "Look at the mess I made. I like you desperate like this. Keep going.",
 "holds the stare"),
("He coughs. She holds his jaw open again and stays upright at the wide distance.",
 "Cough if you need to. Then you open back up. Husband, your hand does not stop.",
 "holds his jaw"),
("She slaps his wet face and points at his mouth. She stays upright.",
 "Open. I was not finished with your mouth. Watch me make him take it.",
 "holds the point at his mouth"),
("She pisses the rest into his mouth and makes him swallow. She stays upright at the wide distance the whole time.",
 "Last of it. Swallow. You are perfect right there. Do not look away.",
 "holds the last of the stream in his mouth"),
("She looks at the wet tile and at him, and stays upright, cold and pleased.",
 "He is soaked and still kneeling. I am not close to done. Keep that hand moving.",
 "holds the pleased stare"),
("The black strap is in her hand. She sets the head of it on his lips and stays upright at the wide distance.",
 "Open your throat. This is next. Husband, watch it go in and keep stroking.",
 "holds the strap on his lips"),
("She pushes the strap into his throat. He gags. She stays upright at the wide distance and does not pull back.",
 "All the way in. He gags and he takes it. You look so good watching him choke on it.",
 "holds the strap deep in his throat"),
("She holds the strap deep in his throat. Drool runs onto the wet tile. She stays upright.",
 "Hold it. Breathe when I say. Keep that hand steady. I like this part.",
 "holds the strap buried in his throat"),
("She pulls the strap out. He gags and drools. She stays upright at the wide distance.",
 "One breath. That is all he gets. You stay right on that pace for me.",
 "holds the strap just off his lips"),
("She pushes the strap back into his throat and holds his hair. She stays upright.",
 "Back in. Deeper. He does not get to decide. Keep going, my husband.",
 "holds the strap back in his throat"),
("Drool and piss mix on the tile under his face. The strap stays in his throat. She stays upright.",
 "Look at the floor. Look at his throat. I am not easing off. Your hand stays moving.",
 "holds him down on the strap"),
("She pulls the strap out and slaps his wet face. He is gasping. She stays upright at the wide distance.",
 "Enough of his mouth. He is going on his face now. Stay with me.",
 "holds the slap"),
("She puts him face-down on the wet tile and plants a hand between his shoulders.",
 "Down. Face in it. You keep watching and you keep that hand moving.",
 "holds him face-down"),
("She grabs a fistful of his hair and pulls his head up just enough so his face stays visible in the wide view.",
 "I want you to see his face while I fuck him. Keep going. Do not rush.",
 "holds his hair"),
("She pushes the strap into his ass in one hard stroke. She does not start slow. She stays upright.",
 "In his ass. No warm-up. That is how I wanted it. You are doing so well.",
 "holds the strap buried in his ass"),
("She fucks his ass hard. His hands claw the tile. She does not slow down. She stays upright at the wide distance.",
 "Harder. He can claw all he wants. I am not stopping. Keep that hand moving.",
 "holds the hard pace"),
("He tries to crawl forward. She hauls him back by the hair and keeps thrusting.",
 "Stay down. You do not crawl away from me. Husband, look at what I do to him.",
 "holds his hair and the pace"),
("She keeps the same rough pace and talks while staying upright, cold and pleased.",
 "He is crying. Good. I like it. You look desperate and I like that too.",
 "holds the pace and the eye contact"),
("She slaps his ass between thrusts and stays upright at the wide distance.",
 "This is what he is for. Your hand stays nice and steady. Do not come until I count.",
 "holds the slap and the thrusts"),
("She pulls his head back farther so his wet face is clear, and she keeps fucking him.",
 "Eyes open. Let my husband see you. I am still not slowing down.",
 "holds his face up"),
("She fucks him harder. The strap stays the same thick black one. She stays upright at the wide distance.",
 "Deeper. He takes it because I said so. Keep going for me, nice and even.",
 "holds the harder pace"),
("She comments while staying upright while he sobs under her and she does not ease off.",
 "You are perfect right there. Watching. Stroking. Waiting for me to say when.",
 "holds the eye contact"),
("She gives him a few last hard thrusts, still upright at the wide distance.",
 "Almost done with his ass. Not done with you. Stay on that pace.",
 "holds the last hard thrusts"),
("She pulls the strap out, spreads him with one hand, and stays upright at the wide distance.",
 "Open. I want you to see his hole. Keep that hand moving while I look at it.",
 "holds him spread"),
("She pisses on his hole. It runs over his ass and onto the tile. She stays upright.",
 "Right on his hole. Look at it. You are doing so good. Do not look away.",
 "holds the stream on his hole"),
("She moves the stream up his back and over his shoulders. He stays face-down.",
 "Down his back too. Soak him. I like you this desperate. Keep going.",
 "holds the stream on his back"),
("The piss stops. She sets her bare foot on the back of his neck and stays upright at the wide distance.",
 "Foot on his neck. He stays down. You earned the count. Eyes on me.",
 "holds her foot on his neck"),
("She presses her foot down a little and stays upright at the wide distance. He does not get up.",
 "Stay under my foot. I decide when this ends. Keep that hand moving for the count.",
 "holds her foot on his neck"),
("She starts the count, foot still on his neck, staying upright.",
 "Ten. Nine. Eight. Keep that hand going. I am watching you. Do not slow down.",
 "holds the count and her foot on his neck"),
("She keeps counting, cold and steady, the man still under her foot.",
 "Seven. Six. Five. Stay with me. You look so good right there. Almost.",
 "holds the count"),
("She stays at the same wide distance and keeps the numbers going.",
 "Four. Three. Two. Do not look away from me now. Stay with me.",
 "holds the wide stance and the count"),
("She stays upright without moving closer, foot still on his neck.",
 "One. Come for me. Right now. I want to see it. That is it.",
 "holds the unblinking look"),
]


def prompt(action, line, hold):
    return (f"{action} {CAM} {VOICE} {SAY}, <d>[English] {line}</d> "
            f"She closes her lips and {hold}. "
            f"She is still upright at the full-body wide distance when the shot ends, still doing that to the kneeling man. "
            f"Her face stays back with her body. She does not demonstrate the words with a reach toward the camera.")


def main():
    if len(SHOTS) != 49:
        raise SystemExit(f"expected 49 shots, got {len(SHOTS)}")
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
        if "<Audio 1>" not in text or "<d>[English]" not in text:
            raise SystemExit(f"shot {index} is missing the voice or dialogue tag")
        prompts.append(text)
    start = PRESETS / "Her seated portrait - IMG_3517.png"
    pictures = [PRESETS / "Her in daylight - IMG_0976.png", PRESETS / "Her alternate angle - IMG_5299.png"]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")
    out = ROOT / "session" / "queue-projects" / "tile-video.json"
    out.write_text(json.dumps({
        "name": "Tile video",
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
