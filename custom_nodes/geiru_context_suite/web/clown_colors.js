// Every Geiru Context Suite node is pink, so they stand out in any workflow.
// A colour you set yourself on a node (right-click > Colors) is saved with the workflow and kept.
import { app } from "../../scripts/app.js";

const CLOWN_NODES = new Set([
    "H3ClownContextExperimental",
    "H3BlockTailAnchorExperimental",
    "H3ClownShotCounter",
    "H3ClownChain",
    "H3ClownKeyframe",
    "H3ClownLateLock",
    "H3ClownContextNoise",
    "H3ClownHybridWindows",
    "GeiruH3ContextTrimExperimental",
    "GeiruSaveLatent",
    "GeiruLoadLatent",
]);
const TITLE_PINK = "#c2407a";
const BODY_PINK = "#6e2347";
// Geiru Save / Load Latent: pink title, black body
const BLACK_BODY = new Set(["GeiruSaveLatent", "GeiruLoadLatent"]);

app.registerExtension({
    name: "clown.context.suite.colors",
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (!CLOWN_NODES.has(nodeData.name)) return;
        const onCreated = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            const r = onCreated?.apply(this, arguments);
            this.color = TITLE_PINK;
            this.bgcolor = BLACK_BODY.has(nodeData.name) ? "#000000" : BODY_PINK;
            return r;
        };
    },
});
