"""샘플 리포트 생성: 가짜 취약 앱과 안전한 앱을 만들어 점검하고 docs/samples/에 저장한다.

python3 scripts/make_samples.py
"""

import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(HERE), str(HERE / "tests")]

from sample_apps import build_clean, build_vulnerable  # noqa: E402
from vibecheck import report  # noqa: E402
from vibecheck.scanner import scan  # noqa: E402

out_dir = HERE / "docs" / "samples"
out_dir.mkdir(parents=True, exist_ok=True)

for name, builder in [("sample-vulnerable-app", build_vulnerable), ("sample-clean-app", build_clean)]:
    with tempfile.TemporaryDirectory() as td:
        result = scan(builder(Path(td)), use_external=False)
        (out_dir / f"{name}.html").write_text(report.to_html(result, name), "utf-8")
        (out_dir / f"{name}.md").write_text(report.to_markdown(result, name), "utf-8")
        print(f"{name}: {result.score}점 ({result.grade}) · {result.verdict} · {len(result.findings)}건")
