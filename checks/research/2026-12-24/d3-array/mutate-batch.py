from pathlib import Path
import sys
p=Path(sys.argv[1])/'src/quantile.js'
s=p.read_text()
a=s.index('export function quantiles(')
b=s.index('export function quantileSorted(',a)
mutant="""export function quantiles(values, probabilities, valueof) {
  const prepared = Float64Array.from(numbers(values, valueof));
  const result = [];
  for (const p of probabilities) result.push(quantile(prepared, p));
  return result;
}

"""
assert a>=0 and b>a
p.write_text(s[:a]+mutant+s[b:])
