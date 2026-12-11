"""Build the bedroom-to-street queue for review. This file does not start a render."""
import json
from pathlib import Path

ROOT = Path(r"D:\AI\H3 Clip Studio")
PRESETS = ROOT / "identity-presets"
NAILS = ("Every fingernail and every toenail has a fresh French manicure and French pedicure: "
         "a pale pink nail bed with a crisp bright white tip.")
VOICE = ("Only the woman speaks. Her husband is the off-camera listener. "
         "<Audio 1> is the voice-timbre reference for her speaking voice (S1).")
SAY = "She (S1) holds a commanding stare into the lens and says in a low, rough voice"

CAM = {
    "bed": ("The camera holds a static wide shot at eye level in the bedroom, so her head, "
            "torso, legs, and feet stay in frame and the framing does not change."),
    "bench": ("The camera holds a static side view of her and the spanking bench, so her face, "
              "naked body, the bench, and both men stay in frame and the framing does not change."),
    "under": ("The camera holds a static low angle from beneath her, so her pussy stays in frame "
              "and her face stays visible above, looking down toward the lens."),
    "house": ("The camera stays a steady full-body distance in front of her inside the house, "
              "so her head, torso, legs, and feet stay in frame and the framing does not change."),
    "walk": ("The camera stays a steady full-body distance in front of her on the sidewalk in daylight, "
             "so her head, torso, pussy, legs, and feet stay in frame and the framing does not change."),
    "car": ("The camera holds a static side view beside the car, so her face, her naked body over the hood, "
            "and the man behind her stay in frame and the framing does not change."),
    "steps": ("The camera holds a static front view at the front steps, so her face, naked body, and legs "
              "stay in frame with the sidewalk behind her and the framing does not change."),
    "end": ("The camera holds a static medium shot in the bedroom, so her face and naked body stay in frame "
            "as she sits on the bed, with the empty spanking bench behind her."),
}

# camera, action, spoken line, pose she holds after the line
SHOTS = [
("bed", "She stands in a bedroom in blue jeans and a plain white T-shirt, both hands rubbing slowly over her stomach and hips.",
 "Take your cock out and watch me. You do not stroke until I tell you, good boy.",
 "holds her hands on her hips"),
("bed", "Her hands slide up over the white T-shirt and rub her breasts through the cloth. She stays standing in the jeans.",
 "Eyes on my tits through this shirt. Hold that cock. No stroking yet, my husband.",
 "holds her hands on her breasts"),
("bed", "She rolls her hips once and rubs both hands down the front of her jeans, still standing, still dressed.",
 "Look at my hands on these jeans. One slow stroke, then stop. I own that cock.",
 "holds her hands on the front of her jeans"),
("bed", "Two nude adult men carry a wooden spanking bench in through the bedroom door behind her. She stays dressed and keeps her eyes on the lens.",
 "Is this what you want? You want to see me get fucked? Keep that cock in your hand.",
 "holds still while the men carry the bench"),
("bed", "The two nude men set the spanking bench down beside her. She stays standing in the white T-shirt and jeans, watching the lens.",
 "They are setting it up for me. Stroke slow. You are going to watch every second, good boy.",
 "holds still beside the bench"),
("bed", "The men finish placing the bench and step back. She rests one hand on it, still dressed, and stares into the lens.",
 "The bench is ready. Hand still. Watch me take these clothes off for them, my husband.",
 "holds her hand on the bench"),
("bed", "She grips the bottom of the white T-shirt and pulls it up over her stomach. The jeans stay on.",
 "Slow down. Watch this shirt come up. One stroke while I lift it, then hold.",
 "holds the shirt halfway up"),
("bed", "She pulls the T-shirt off over her head and drops it. She is bare from the waist up, still in the jeans.",
 "Shirt's off. Look at my tits. Slow strokes. You do not come while I strip, good boy.",
 "holds still with the shirt on the floor"),
("bed", "Both hands cup her bare breasts and squeeze them. She stays standing in the jeans beside the bench.",
 "Squeeze with me. Stroke from the base to the tip. Eyes on these tits, my husband.",
 "holds the squeeze"),
("bed", "Her hands leave her breasts and unbutton the jeans. She stays standing, chest bare, eyes on the lens.",
 "Hands off the fast strokes. Watch my jeans open. Slow. You follow my hands, good boy.",
 "holds the jeans unbuttoned"),
("bed", "She pushes the jeans down over her hips and thighs. She is not wearing anything underneath.",
 "There. No panties. Watch them come down. One long stroke, then stop, my husband.",
 "holds the jeans at her thighs"),
("bed", "She steps out of the jeans and stands naked beside the bench, hands at her sides, looking into the lens.",
 "I'm naked. Look at all of me. Hold that cock still. The bench is next, good boy.",
 "holds still, naked"),
("bench", "She turns and puts one knee on the spanking bench. The two nude men stand on either side. She looks back at the lens.",
 "Watch me climb on. Stroke slow. You wanted to see me get fucked, my husband.",
 "holds one knee on the bench"),
("bench", "She climbs fully onto the bench on her hands and knees, naked, ass toward one end and face toward the other.",
 "I'm on it. Keep stroking. Slow. Do not come. They are about to tie me down.",
 "holds the hands-and-knees pose"),
("bench", "One nude man ties her wrists to the front of the bench. She stays naked on her hands and knees and looks toward the lens.",
 "Wrists first. Look at me getting tied. Long slow strokes. You just watch, good boy.",
 "holds still while her wrists are tied"),
("bench", "The other nude man ties her ankles to the bench. She stays naked and bound, side-on to the camera.",
 "Ankles too. I cannot move. Stroke for your wife tied down like this, my husband.",
 "holds the tied pose"),
("bench", "She tests the ropes once, then settles. Both men stand back. She is naked and tied, looking toward the lens.",
 "This is what you wanted. Hand moving slow. You are going to watch them use me.",
 "holds still in the ropes"),
("bench", "She turns her face toward the lens with a cool stare, still tied and naked on the bench, the men waiting.",
 "Not yet. Keep that cock stroking. Let me tell you what they are about to do.",
 "holds the stare"),
("bench", "One nude man steps in front of her face. His cock is level with her mouth. The other man stays behind her.",
 "Here he is. Eyes on his cock at my mouth. Slow strokes. Do not look away.",
 "holds her face beside his cock"),
("bench", "She opens her mouth and looks past him at the lens, still tied, not taking him in yet.",
 "You want this in my mouth, don't you? Stroke. I decide when he gets it, good boy.",
 "holds her mouth open"),
("bench", "She takes the man's cock into her mouth and starts a slow blowjob. She stays tied on the bench.",
 "In my mouth. Match this slow pace. Your hand follows my lips, my husband.",
 "keeps the slow blowjob"),
("bench", "She pulls her mouth off his cock, spit on her lip, and looks at the lens.",
 "Break. Look at my wet mouth. Keep stroking. He is not done, and neither are you.",
 "holds her mouth just off his cock"),
("bench", "She takes him back into her mouth and sucks a little deeper, still tied, the side view unchanged.",
 "Back on his cock. Deeper strokes with your hand. Same depth as my mouth, good boy.",
 "keeps sucking"),
("bench", "The second nude man steps between her legs behind her while she keeps sucking the man at her face. His cock rests against her pussy. She never lets the cock leave her mouth.",
 None,
 "keeps sucking while he waits at her pussy"),
("bench", "She pulls her mouth off his cock, spit on her lip, and looks toward the lens. The man behind her stays pressed to her pussy. Her mouth stays empty while she talks.",
 "Watch both. My mouth and my pussy. Do not come. You only get to stroke, my husband.",
 "holds her mouth just off his cock"),
("bench", "She takes him back into her mouth as the man behind her pushes his cock into her pussy. She stays tied, and her mouth stays full for the whole shot.",
 None,
 "keeps both cocks in place and keeps sucking"),
("bench", "Both men fuck her at a steady pace, one in her mouth and one in her pussy. She stays tied on the bench and does not pull her mouth off.",
 None,
 "keeps taking both without pulling off"),
("bench", "She pulls her mouth off his cock and looks toward the lens while the man behind her keeps fucking her pussy. Her mouth stays empty while she talks.",
 "I love this cock in my pussy. You hear me? Faster strokes. Do not come yet.",
 "holds her wet mouth just off his cock"),
("bench", "She takes him back into her mouth and sucks while the man behind her keeps fucking her pussy in long strokes. Her mouth stays full.",
 None,
 "keeps sucking in time with his thrusts"),
("bench", "She pulls off, spit on her chin, and looks toward the lens while the man behind her keeps fucking her pussy. Her mouth stays empty while she talks.",
 "Look at me taking it. Your hand stays moving. I am loving every inch of him.",
 "holds her mouth just off his cock"),
("bench", "She takes the cock deep again and moans around it while both men keep a steady pace. Her mouth stays full the entire shot.",
 None,
 "keeps him deep and moans around him"),
("bench", "The man at her mouth holds her head and keeps his cock in her mouth. The man behind her keeps fucking her pussy. She stays on him.",
 None,
 "stays on his cock while he holds her head"),
("bench", "The man at her mouth fucks her mouth faster while she stays on his cock. The man behind her keeps fucking her pussy.",
 None,
 "takes the faster thrusts without pulling off"),
("bench", "He fucks her mouth faster still. She drools and moans around his cock, tied, while her pussy stays full. She does not pull off.",
 None,
 "keeps her mouth on him through the fast thrusts"),
("bench", "He shoves his cock down her throat in one hard thrust and comes. Her throat works as she swallows. She stays on his cock.",
 None,
 "swallows around his cock and stays on him"),
("bench", "He pulls out. She swallows, opens her mouth toward the lens, and moans, with cum on her tongue.",
 "I swallowed him. Look at my mouth. Start stroking again, slow. My pussy is next.",
 "holds her mouth open toward the lens"),
("under", "The camera slides underneath her, looking up at her pussy and her face while the man behind her is still inside her.",
 "Eyes down here. Watch my pussy from underneath. Slow strokes. He is still fucking me.",
 "looks down toward the lens"),
("under", "The man behind her thrusts into her pussy, seen from below. Her face stays in frame, looking down.",
 "Look up at my face while you watch him fuck me. Stroke. I want you to see it go in.",
 "holds her eyes on the lens"),
("under", "He fucks her in steady strokes from that low angle. Her tied body stays in place. She keeps looking down.",
 "Count his thrusts with your hand. One stroke each time he pushes in. Do not come.",
 "keeps looking down"),
("under", "She talks down at the lens while his cock keeps working in her pussy. Her face stays above the shot.",
 "You are under me like you should be. Watch it. Stroke. He is about to come inside.",
 "holds the look down"),
("under", "He thrusts one final time and comes deep inside her pussy. She stares down at the lens.",
 "Now. Watch him come in my pussy. Freeze your hand. You do not come with him.",
 "holds still and looks down"),
("under", "She stays looking down, pussy full and leaking, and gives a small mean smile at the lens.",
 "It's in me. Deep. Hold that cock and ache. You only got to watch, my husband.",
 "holds the smile and the eye contact"),
("bench", "The camera rises back to the side view. She is still tied and leaking, with both men beside the bench.",
 "Back where you can see all of me. One slow stroke. They are going to untie me now.",
 "holds still on the bench"),
("bench", "The men untie her wrists. She flexes her hands and looks toward the lens, still naked on the bench.",
 "Wrists are free. Keep stroking slow. Watch me get off this bench, good boy.",
 "holds her freed hands where they can be seen"),
("bench", "They untie her ankles. She climbs off and stands naked, with cum on her thigh and on her mouth.",
 "I'm up. Look at what is leaking out of me. Stroke. We are leaving this room.",
 "stands beside the bench"),
("house", "She walks out of the bedroom door, naked and unhurried, looking back toward the lens.",
 "Follow me. One hand on that cock. Slow. The house gets to see me like this too.",
 "keeps walking through the doorway"),
("house", "She walks down the hall, naked, one hand brushing her breast, full body in frame.",
 "Hallway. Stroke if you can see my tits. Slow down when I turn a corner, my husband.",
 "keeps walking"),
("house", "She passes through the living room toward the front of the house, still naked and still leaking.",
 "Keep up. Look at my ass and my pussy while I walk. Steady strokes. Do not come.",
 "keeps walking"),
("house", "She reaches the front door, puts her hand on it, and looks back at the lens, naked.",
 "This door opens and I am outside. Hold your stroke. Watch me walk out like this.",
 "holds the door handle"),
("walk", "She opens the front door and steps outside, naked, into daylight, and looks at the lens.",
 "Out. Is this what you want? All the neighbors seeing me like this? Stroke slow.",
 "stands just outside the door"),
("walk", "She walks down the front path toward the sidewalk, naked and unashamed, talking to the lens.",
 "Come on. Down the walk. Hand moving. I want the street to get a look at me.",
 "keeps walking"),
("walk", "She steps onto the sidewalk and keeps walking. A neighbor notices her and turns to look.",
 "He sees me. Stroke. Every person who looks at my body, your hand moves, good boy.",
 "keeps walking"),
("walk", "She walks on. Two people pass and stare at her naked body. She does not cover herself.",
 "Let them stare. Slow strokes. This pussy and these tits are on the sidewalk for you.",
 "keeps walking"),
("walk", "A man walking by reaches out and gropes her breast. She allows it and looks at the lens.",
 "His hand is on my tit. Stroke for that. You only get to watch a stranger touch me.",
 "keeps walking while he gropes her"),
("walk", "She keeps walking. Another person gropes her ass and her waist. She stays in control and looks at the lens.",
 "Hands on my ass now. Match them. Rub the head of your cock while you walk with me.",
 "keeps walking"),
("walk", "She walks farther down the sidewalk, naked, while people glance from porches and passing cars.",
 "More eyes. More strokes. Do not come. I am not done showing your wife off yet.",
 "keeps walking"),
("walk", "A woman and a man both look her over as they pass. The man brushes her breast. She stays calm.",
 "They can touch. You cannot. Stroke and stay behind that rule, my husband. Good boy.",
 "keeps walking"),
("walk", "She stops on the sidewalk and turns fully toward the lens. People are still around her.",
 "Stop walking. Hand on your cock. I am picking someone to clean up what he left in me.",
 "holds still and faces the lens"),
("walk", "She catches one man's wrist and points at the ground. He kneels in front of her. The others stand back.",
 "On his knees. Watch. Slow strokes. Nobody else touches me unless I say so.",
 "holds his wrist"),
("walk", "She pulls his face in between her legs. His mouth meets her pussy. She looks at the lens over his head.",
 "His mouth is on my pussy. Stroke slow. He is cleaning another man's cum out of me.",
 "holds his head there"),
("walk", "She keeps him licking, one hand in his hair, naked on the sidewalk, eyes on the lens.",
 "Right there. Same speed as his tongue. You do not get to lick me. You just stroke.",
 "keeps his mouth on her"),
("walk", "Her hips tilt a little and she talks to the lens while he keeps his mouth on her pussy.",
 "That feels good. Edge that cock. He is tasting what you watched go inside me, good boy.",
 "keeps the slight tilt of her hips"),
("walk", "She eases his head back so her wet pussy is visible, and she looks straight into the lens.",
 "Look at my pussy after his mouth. Hold your stroke. We are not finished outside.",
 "holds him just off her pussy"),
("walk", "She steps past him. He stays kneeling. She looks toward a parked car, then back at the lens.",
 "Up. Follow me to that car. One slow stroke. I am going to bend over the hood.",
 "starts walking toward the car"),
("car", "She lays both hands on the hood of the car, still naked, and looks back at the lens.",
 "Hands on the hood. Stroke. Watch my ass. A man is going to fuck me right here.",
 "holds her hands on the hood"),
("car", "She bends over the hood, back arched, legs apart, face turned to the lens. A nude man steps in behind her.",
 "Bent over. Eyes on my face. Slow strokes. He is lining up with my pussy, good boy.",
 "holds the bend"),
("car", "The man pushes his cock into her pussy from behind. She moans and keeps looking back at the lens.",
 "He's in. Match him. One stroke of your cock for each thrust. Start at one.",
 "takes the first thrusts"),
("car", "He thrusts again over the hood. She counts out loud and keeps looking back.",
 "Two. Stay with him. Do not go faster than his cock in my pussy, my husband.",
 "holds the count"),
("car", "He keeps fucking her over the hood. She counts the next thrusts while looking back at the lens.",
 "Three. Four. Rub the head, then down. You are only copying him. Do not come.",
 "keeps looking back"),
("car", "She grips the hood and talks over his thrusts, still looking back at the lens.",
 "Five. Slower. He is deeper than you get to be. Keep that exact pace, good boy.",
 "holds the slower pace"),
("car", "She sees that he is close and speaks sharply back at the lens. Her hands stay on the hood.",
 "Freeze. Hand still. He is about to come in me and you are not allowed to.",
 "holds still"),
("car", "The man thrusts in and comes inside her pussy. She moans, then looks back with a calm stare.",
 "He came. You didn't. Stay frozen. Watch it leak while you ache, my husband.",
 "holds the bend and the stare"),
("steps", "She straightens up off the hood, naked, cum on her thighs, and walks toward the front steps.",
 "Let go for a second, then hold it. Follow me to the steps. We are not done.",
 "walks toward the steps"),
("steps", "She sits on the front steps facing the street and the lens, knees apart, pussy visible.",
 "Sit with me. Cock back in your hand. Do not stroke until the rule starts, good boy.",
 "holds the seated pose"),
("steps", "She leans back on her hands, legs spread, and looks straight into the lens.",
 "New rule. If someone looks at me, you stroke. If they look away, you stop.",
 "holds the spread pose"),
("steps", "A person walks by and looks at her. She holds their attention, then looks back at the lens.",
 "He's looking. Stroke. Nice and slow. Let him see your wife's used pussy, good boy.",
 "holds eye contact with the lens"),
("steps", "The person looks away and keeps walking. She raises one finger and stares at the lens.",
 "He looked away. Stop. Hand still on your cock. You move only when I am being watched.",
 "holds one finger up"),
("steps", "A man steps close and gropes both of her breasts while she sits spread on the steps.",
 "Both tits. Stroke again. He can grab them. You just sit there and take the rule.",
 "lets him grope her"),
("steps", "She keeps her eyes on the lens while his hands stay on her breasts. Her pussy stays in frame.",
 "You're close. I can tell. Slow that hand down. You are not coming on my steps.",
 "holds his hands on her breasts with her stare"),
("steps", "She brushes his hands off and brings her knees halfway together, still seated and still in charge.",
 "Not yet. Hands off me. Stand up and follow me back inside. Hold your cock.",
 "starts to stand"),
("house", "She stands and walks back to the front door, naked, looking over her shoulder at the lens.",
 "Inside. One slow stroke for the walk. Then you hold it until I am on the bed.",
 "walks to the door"),
("house", "She walks back through the living room, naked and calmer, full body still in frame.",
 "Through the house. Hand still. Look at the mess on my thighs. That was never yours.",
 "keeps walking"),
("end", "She walks into the bedroom. The empty spanking bench is behind her. She looks at the lens.",
 "Back in here. The bench is empty. Hold that cock. I am the only one left to watch.",
 "stands in the bedroom"),
("end", "She sits on the edge of the bed, facing the lens, naked, knees apart, the bench behind her.",
 "Sit. Eyes on mine. Cock in your fist. You do not stroke until the count starts.",
 "holds her seat on the bed"),
("end", "She leans a little closer, serious, and looks straight into the lens. Her naked body stays in frame.",
 "They already came in my mouth and my pussy. You watched every bit of it, my husband.",
 "holds the lean"),
("end", "She lifts her chin and gives the order, still seated naked on the bed.",
 "Ten strokes. Then you come. Look at me the whole time. Start now. Ten. Nine.",
 "holds the stare"),
("end", "She keeps counting, one hand resting on her thigh beside her pussy, eyes locked on the lens.",
 "Eight. Seven. Six. Stroke all the way down. Do not close your eyes, good boy.",
 "holds the count"),
("end", "She leans in, voice steady, and keeps the count going. The bench stays empty behind her.",
 "Five. Four. Three. Faster. Stay on my eyes. You are about to give it to me.",
 "holds the lean"),
("end", "She nods once, sharp, still looking into the lens from the edge of the bed.",
 "Two. One. Now. Come for me. Look at my face while you finish, my husband.",
 "holds the nod"),
("end", "She watches the lens without blinking while he finishes, naked on the bed, calm and in charge.",
 "All of it. Do not look down. Your wife watched you come after everyone else used her.",
 "holds the unblinking look"),
("end", "She gives one small nod and stays seated, naked, eyes on the lens, the empty bench behind her.",
 "Good boy. That's mine. Hand still. You are done when I say you are done, my husband.",
 "holds the nod"),
]


def prompt(camera, action, line, hold):
    nails = NAILS
    if any(word in action.lower() for word in ("toe", "sole", "foot", "feet")):
        nails += " The white tips on her toenails stay clearly visible."
    if line is None:
        # A full mouth cannot also deliver the line. The next shot speaks.
        return (f"{action} Her mouth stays on his cock for this entire shot. She does not speak, does not pull off, "
                f"and does not turn toward the lens to talk. Muffled moans only. {nails} {CAM[camera]} {VOICE} "
                f"She keeps the same act going and {hold}.")
    return (f"{action} {nails} {CAM[camera]} {VOICE} {SAY}, <d>[English] {line}</d> "
            f"She closes her lips and {hold}.")


def main():
    if len(SHOTS) != 91:
        raise SystemExit(f"expected 91 shots, got {len(SHOTS)}")
    prompts = []
    for index, (camera, action, line, hold) in enumerate(SHOTS, 1):
        if camera not in CAM:
            raise SystemExit(f"shot {index} has an unknown camera")
        if line is not None:
            words = line.split()
            if not line.endswith((".", "?", "!")):
                raise SystemExit(f"shot {index} line needs ending punctuation")
            if not 12 <= len(words) <= 32:
                raise SystemExit(f"shot {index} has {len(words)} words: {line}")
        text = prompt(camera, action, line, hold)
        if "\n---" in text or text.startswith("---"):
            raise SystemExit(f"shot {index} contains a separator")
        for banned in ("subject_definitions", "retention_analysis", "detailed_description",
                       "overall_soundscape", "non_diegetic_music"):
            if banned in text:
                raise SystemExit(f"shot {index} contains {banned}")
        if "<Audio 1>" not in text:
            raise SystemExit(f"shot {index} is missing the voice reference")
        if line is None:
            if "<d>" in text or "says in a low" in text:
                raise SystemExit(f"shot {index} still has spoken dialogue")
            if "does not speak" not in text:
                raise SystemExit(f"shot {index} does not keep her mouth busy")
        elif "<d>[English]" not in text:
            raise SystemExit(f"shot {index} is missing the dialogue tag")
        prompts.append(text)
    start = PRESETS / "Her bedroom start - white shirt jeans.jpeg"
    pictures = [PRESETS / "Her in daylight - IMG_0976.png", PRESETS / "Her alternate angle - IMG_5299.png"]
    audio = PRESETS / "Her voice.wav"
    for path in (start, *pictures, audio):
        if not path.is_file():
            raise SystemExit(f"missing {path.name}")
    data = {
        "name": "Bench video",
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
        "target_seconds": 900,
    }
    out = Path(__file__).with_name("bench-video.json")
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    spoken = [len(s[2].split()) for s in SHOTS if s[2] is not None]
    print(f"shots {len(prompts)} silent {sum(s[2] is None for s in SHOTS)} words {min(spoken)}-{max(spoken)} file {out.name}")


if __name__ == "__main__":
    main()
