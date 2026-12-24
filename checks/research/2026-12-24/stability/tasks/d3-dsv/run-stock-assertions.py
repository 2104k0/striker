"""Run pinned stock test assertions against a source checkout with node:test.
No external dependency is installed. One csv-spectrum test is explicitly skipped.
The adapter changes only import resolution and the external fixture skip.
"""
import pathlib, subprocess, sys, tempfile
stock=pathlib.Path(sys.argv[1]).resolve(); candidate=pathlib.Path(sys.argv[2]).resolve()
with tempfile.TemporaryDirectory(prefix='striker-dsv-tests-') as tmp:
    root=pathlib.Path(tmp)
    (root/'table.js').write_bytes((stock/'test/table.js').read_bytes())
    (root/'package.json').write_text('{"type":"module"}\n')
    paths=[]
    for test in sorted((stock/'test').glob('*-test.js')):
        text=test.read_text().replace('from "vitest"', 'from "node:test"').replace('from "d3-dsv"', 'from "'+(candidate/'src/index.js').as_uri()+'"')
        if 'csv-spectrum' in text:
            text=text.replace('import spectrum from "csv-spectrum";','').replace('it("csvParse(string) passes the csv-spectrum test suite"','it.skip("csvParse(string) passes the csv-spectrum test suite"')
        out=root/test.name;out.write_text(text);paths.append(str(out))
    result=subprocess.run(['node','--test','--test-reporter=tap',*paths],cwd=stock,env={**__import__('os').environ,'TZ':'America/Los_Angeles'})
    raise SystemExit(result.returncode)
