"""Build the mattress queue for review. This file does not start a render."""
import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
VOICE = ("Only the woman speaks. Her husband is the off-camera listener. "
         "<Audio 1> is the voice-timbre reference for her speaking voice (S1).")
QUIET = ("Nobody speaks. There are no words. "
         "<Audio 1> is a timbre reference for wordless breath and moans only, not for speech.")
SAY = "She (S1) looks into the lens and says in a hoarse, steady voice"
CAM = ("The camera holds a static side view of a bare mattress under one lamp for the entire shot, "
       "including the last frame, so her whole body and the one adult man stay in frame. "
       "The camera does not move closer and does not become a close-up. "
       "Her hands stay in the action and never come toward the lens.")

# action, spoken line or None, what she holds, why she is quiet
SHOTS = [
("She kneels naked on a bare mattress, one lamp behind her, one adult man waiting at the edge. She looks into the lens.",
 "Stay with me. I want him to hurt me tonight. Keep that hand moving, nice and easy.",
 "holds the kneel and the eye contact", None),
("A belt and a cloth gag lie on the mattress in front of her knees. She looks at them, then back at the lens.",
 "There is the belt and the gag. I am asking for this. Stay with me, my husband.",
 "holds still on her knees", None),
("She rests two fingers on the man's arm, showing the lens the tap, then looks back into the camera.",
 "If I say stop, that is part of it. Two taps on his arm is the only real end. Keep going.",
 "holds two fingers on his arm", None),
("The man steps closer. She stays kneeling and naked, eyes on the lens, and gives a small nod.",
 "He is right here. I am ready. Keep that hand moving and do not look away from me.",
 "holds the nod", None),
("She lifts the gag to her lips and pauses, still looking into the lens, mouth still empty.",
 "Eyes on mine. I am putting this in. Stay with me while I can still talk to you.",
 "holds the gag at her lips", None),
("She sets the gag in her mouth and bites down. She looks into the lens and breathes through her nose.",
 None, "holds the gag in and the eye contact",
 "The gag stays in her mouth for this entire shot."),
("She bends forward on the mattress. The man brings the belt down across her ass. Her eyes stay on the lens.",
 None, "holds the bend and the eye contact",
 "The gag stays in her mouth for this entire shot."),
("The belt lands again on her ass. She flinches and moans into the gag, still looking toward the lens.",
 None, "holds the flinch",
 "The gag stays in her mouth for this entire shot."),
("He belts the backs of her thighs. She stays on her knees and does not tap his arm.",
 None, "holds still for the belt",
 "The gag stays in her mouth for this entire shot."),
("He pauses with the belt raised. She looks back at the lens, gagged, and nods once.",
 None, "holds the nod",
 "The gag stays in her mouth for this entire shot."),
("The belt comes down harder across her ass. She moans into the gag and keeps her eyes on the lens.",
 None, "holds the moan and the eye contact",
 "The gag stays in her mouth for this entire shot."),
("Another strike lands on her thighs. Her hands clutch the mattress. She does not tap him.",
 None, "holds the mattress and the eye contact",
 "The gag stays in her mouth for this entire shot."),
("She settles, ass and thighs marked, and looks into the lens while the belt hangs at his side.",
 None, "holds still and looks into the lens",
 "The gag stays in her mouth for this entire shot."),
("He rests the belt on the mattress. She stays bent and gagged, breathing, eyes wet, looking at the lens.",
 None, "holds the bent pose",
 "The gag stays in her mouth for this entire shot."),
("He spits on her cheek. The gag stays in. She looks into the lens.",
 None, "holds still with spit on her cheek",
 "The gag stays in her mouth for this entire shot."),
("He spits again, across her gagged mouth. She does not tap. Her eyes stay on the lens.",
 None, "holds the eye contact",
 "The gag stays in her mouth for this entire shot."),
("Spit shines on her face. She stays kneeling on the mattress and looks into the lens.",
 None, "holds still with spit on her face",
 "The gag stays in her mouth for this entire shot."),
("He pulls the gag out. Her mouth is open and empty. She does not speak. He steps in front of her face.",
 None, "holds her mouth open and empty",
 "Her mouth is empty and she does not speak."),
("He pushes his cock into her mouth and uses her throat. Her eyes water and stay toward the lens.",
 None, "stays on his cock",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He holds her hair and keeps his cock deep in her throat. She gags and does not tap his arm.",
 None, "stays deep on his cock",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He fucks her throat in steady strokes. Spit runs off her chin onto the mattress. Her eyes stay on the lens.",
 None, "takes the thrusts without pulling off",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He pulls back only enough to let her breathe once, then pushes into her throat again.",
 None, "takes him back down",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He holds her head and uses her throat harder. Tears run into the spit on her face.",
 None, "stays on his cock while he holds her head",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He keeps his cock in her throat. She looks toward the lens, gagging, and does not tap.",
 None, "holds the eye contact with her mouth full",
 "Her mouth stays full of his cock for this entire shot. She does not pull off."),
("He pulls out. She coughs once, mouth empty, and he puts her on her back and folds her legs up.",
 None, "holds her legs folded and does not speak",
 "Her mouth is empty and she only cries. She does not form words."),
("He pushes his cock into her ass. She shakes her head, cries, and does not tap his arm.",
 None, "holds her legs open and cries",
 "Her mouth is empty and she only cries. She does not form words."),
("He fucks her ass in hard strokes. She stares at the lens with tears on her face and does not tap.",
 None, "holds the eye contact while he fucks her ass",
 "Her mouth is empty and she only cries. She does not form words."),
("She clutches the mattress. He does not slow down. She cries and keeps looking into the lens.",
 None, "holds the mattress and the eye contact",
 "Her mouth is empty and she only cries. She does not form words."),
("He thrusts deeper into her ass. Her mouth is open and no words come out. She does not tap.",
 None, "holds her legs open",
 "Her mouth is empty and she only cries. She does not form words."),
("She comes while he is in her ass. Her body shakes. He does not stop. She does not tap.",
 None, "holds the orgasm and the eye contact",
 "Her mouth is empty and she only cries. She does not form words."),
("He keeps fucking her ass after she comes. She sobs and looks into the lens.",
 None, "holds the eye contact while he keeps going",
 "Her mouth is empty and she only cries. She does not form words."),
("He stays buried in her ass and keeps the same hard pace. She is wrecked and still watching the lens.",
 None, "holds still for his thrusts",
 "Her mouth is empty and she only cries. She does not form words."),
("She catches one breath, mouth empty, tears on her face, and looks straight into the lens.",
 "I am here. Look at what he did to me. You are doing so good. I can take more.",
 "holds the eye contact", None),
("He keeps fucking her ass. She looks into the lens and talks to her husband.",
 "Stay with me. He is still in my ass and I want you watching. Keep that hand moving.",
 "holds the eye contact while he fucks her", None),
("Tears keep coming. She does not tap. She looks into the lens.",
 "Do not look away. I am crying and I am okay. You look so good right there.",
 "holds the look", None),
("He does not ease off. She nods at the lens, hoarse and open.",
 "He is not slowing down. I asked him for that. Keep going for me, nice and steady.",
 "holds the nod", None),
("She stares into the lens while he thrusts. Her voice stays steady.",
 "Look at my face. I can take this. You are perfect for staying with me.",
 "holds the stare", None),
("Her stomach tightens. She is getting close again and she keeps looking into the lens.",
 "I am getting close again. Stay at that pace. Do not rush just because I am.",
 "holds the eye contact", None),
("She comes again, eyes open on the lens, while he stays inside her ass.",
 "There. I am coming. Keep that hand moving. Eyes on me while I fall apart.",
 "holds the orgasm and the eye contact", None),
("He is still fucking her after the second orgasm. She looks into the lens and smiles through the tears.",
 "He is still fucking me. I came and he did not stop. You are doing so well.",
 "holds the smile and the eye contact", None),
("Another wave hits her. She does not tap his arm. She keeps her eyes on the lens.",
 "I can feel another one. Stay with me. I want you right on the edge with me.",
 "holds the eye contact", None),
("She comes again, sobbing, eyes open, and she still does not tap.",
 "Yes. Look at me. I am coming again and I am not tapping. Keep going.",
 "holds the orgasm", None),
("She lifts one hand and waves the man back. He pulls out. She stays on the mattress, legs open, looking at the lens.",
 "That is enough of him. I have you. Keep that hand moving while he gets out.",
 "holds her legs open and the wave", None),
("The man is gone. She is alone on the mattress, messy and shaking, eyes on the lens.",
 "He is gone. It is just me. You stayed the whole time. I am so proud of you.",
 "holds the look", None),
("She stays on her back, legs open, and starts the count while looking into the lens.",
 "You earned this ending. Ten. Nine. Eight. Keep that hand going and look at me.",
 "holds the count and the eye contact", None),
("She keeps counting, voice hoarse, eyes locked on the lens.",
 "Seven. Six. Five. Stay with me. Do not slow down. I am right here.",
 "holds the count", None),
("She leans a little toward the lens and keeps the numbers going.",
 "Four. Three. You are doing so good. Keep going. Almost, my husband.",
 "holds the lean and the count", None),
("She nods once, still looking into the lens, and gives him the last breaths.",
 "Two. One more breath. Stay on that pace. I want to watch you finish.",
 "holds the nod", None),
("She watches the lens without blinking and finishes the count.",
 "One. Come for me. Right now. I am watching you. That is it.",
 "holds the unblinking look", None),
]


def prompt(action, line, hold, quiet):
    if line is None:
        return (f"{action} {quiet} She does not speak and does not turn the moment into dialogue. "
                f"No intelligible words. {CAM} {QUIET} She keeps the same act going and {hold}.")
    return (f"{action} {CAM} {VOICE} {SAY}, <d>[English] {line}</d> "
            f"She closes her lips and {hold}.")


def main():
    if len(SHOTS) != 49:
        raise SystemExit(f"expected 49 shots, got {len(SHOTS)}")
    prompts = []
    for index, (action, line, hold, quiet) in enumerate(SHOTS, 1):
        if line is not None:
            words = line.split()
            if not line.endswith((".", "?", "!")):
                raise SystemExit(f"shot {index} line needs ending punctuation")
            if not 12 <= len(words) <= 32:
                raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        elif not quiet:
            raise SystemExit(f"shot {index} is silent and needs a reason")
        text = prompt(action, line, hold, quiet)
        if "\n---" in text or text.startswith("---"):
            raise SystemExit(f"shot {index} contains a separator")
        for banned in ("subject_definitions", "retention_analysis", "detailed_description",
                       "overall_soundscape", "non_diegetic_music"):
            if banned in text:
                raise SystemExit(f"shot {index} contains {banned}")
        if "<Audio 1>" not in text:
            raise SystemExit(f"shot {index} is missing the voice reference")
        if line is None:
            if "<d>" in text or "says in a hoarse" in text:
                raise SystemExit(f"shot {index} still has spoken dialogue")
            if "does not speak" not in text:
                raise SystemExit(f"shot {index} does not stay quiet")
        elif "<d>[English]" not in text:
            raise SystemExit(f"shot {index} is missing the dialogue tag")
        prompts.append(text)
    start = PRESETS / "Her seated portrait - IMG_3517.png"
    pictures = [PRESETS / "Her in daylight - IMG_0976.png", PRESETS / "Her alternate angle - IMG_5299.png"]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path}")
    out = ROOT / "session" / "queue-projects" / "mattress-video.json"
    out.write_text(json.dumps({
        "name": "Mattress video",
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
    spoken = [len(line.split()) for _, line, _, _ in SHOTS if line is not None]
    print(f"shots {len(prompts)} silent {sum(line is None for _, line, _, _ in SHOTS)} "
          f"words {min(spoken)}-{max(spoken)} file {out.name}")


if __name__ == "__main__":
    main()
