"""Export actual Processing markup, CSS and browser controller for offline UI checks."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path.cwd()))

from styles import base, file_review
from ui import js_guards
from ui.layout import post_upload_title_html
from ui.processing_stage import PROCESSING_MARKER_ID, processing_stage_html

styles = []
scripts = []
base.st.markdown = lambda text, **kwargs: styles.append(text)
base.components.html = lambda text, **kwargs: None
base.apply_base_css()
file_review.apply_file_review_css()
js_guards.components.html = lambda text, **kwargs: scripts.append(text)
js_guards.install_upload_interaction_guards(
    processing_stage_html(elapsed_seconds=0, include_slow_message=True)
)

plan = {'forecast_seconds': 60, 'stages': [
    {'id': name, 'expected_seconds': seconds} for name, seconds in [
        ('pre_fusion', 8), ('discovery_1', 30), ('membership_review', 15),
        ('registry_assembly', 3), ('saving', 2), ('file_review_handoff', 2),
    ]
]}
stages = {}
for name in ['pre_fusion', 'discovery_1', 'membership_review', 'complete', 'failed']:
    stages[name] = processing_stage_html(
        marker_id=PROCESSING_MARKER_ID, elapsed_seconds=0,
        processing_phase='failed' if name == 'failed' else name,
        processing_stage_id=name, processing_run_token='processing-fixture-1',
        processing_page_count=2,
        processing_plan=None if name == 'pre_fusion' else plan,
        expected_file_review_seconds=None if name == 'pre_fusion' else 60,
        complete=name in {'complete', 'failed'},
        processing_result_run_id='processing-run-1' if name == 'complete' else None,
        error_message='Processing failed: fixture failure' if name == 'failed' else None,
    )
print(json.dumps({'styles': ''.join(styles), 'script': ''.join(scripts), 'stages': stages, 'referenceHeader': post_upload_title_html('Project')}))
