"""Confirm the reviewed manual B graph matches the product option; label continuation state."""
from pathlib import Path
import json
import sys

TRIAL = Path(__file__).resolve().parent
ROOT = TRIAL.parent.parent
sys.path.insert(0, str(ROOT))
from geiru_project import Take, load_timeline
from geiru_references import ReferenceSet
from geiru_app_engine import build_graph

manifest = json.loads((TRIAL / 'pair-manifest.json').read_text())
b = next(r for r in manifest['results'] if r['label'].startswith('B'))
final = Path(b['final'])
take = Take(final.parent, Path(manifest['input']), 1, None, False, final.parent / 'latents',
            ReferenceSet('her'), anchor_opening=True, audio_mode='silent', model='triprism_her')
prompt = (TRIAL / 'native-prompt.txt').read_text(encoding='utf-8')
product = build_graph(take, manifest['raw_frames'], prompt, manifest['seed'])
(TRIAL / 'B-product-graph.json').write_text(json.dumps(product, indent=2), encoding='utf-8')
rendered = json.loads((TRIAL / 'B-adapter-0.8-graph.json').read_text())
normalized = json.loads(json.dumps(rendered).replace('trial_identity_lora', 'her_identity_lora'))
differences = {k: {'rendered': normalized.get(k), 'product': product.get(k)} for k in normalized.keys() | product.keys()
               if normalized.get(k) != product.get(k)}
(TRIAL / 'B-product-equivalence.json').write_text(json.dumps({'equal_after_node_rename': not differences,
    'only_rename': ['trial_identity_lora', 'her_identity_lora'], 'differences': differences}, indent=2), encoding='utf-8')
assert not differences, differences
sidecar = final.with_suffix('.geiru.json')
state = json.loads(sidecar.read_text(encoding='utf-8'))
(TRIAL / 'B-original-timeline-manifest.json').write_text(json.dumps(state, indent=2), encoding='utf-8')
state['model'] = 'triprism_her'
sidecar.write_text(json.dumps(state, indent=2), encoding='utf-8')
loaded = load_timeline(final)
assert loaded.model == 'triprism_her'
b['continuation_model'] = loaded.model
b['product_graph_matches_after_loader_node_rename'] = True
(TRIAL / 'pair-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print('B timeline continuation model verified:', loaded.model)
print('Product graph equals tested B graph after loader node ID rename.')
