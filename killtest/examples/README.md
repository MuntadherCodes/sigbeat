# Example output (synthetic, not a result)

`dryrun-synthetic/` is the report of `bin/kt dryrun --out <dir> --scale 0.5 --reps 200 --bias F3:n02:4:0.4 --bias F3:n02:5:0.4`.
It ran on generated data at half the real day length, with a 0.4 Δ₀ bias planted in field 3 of node n02 on the
test days. It shows what the real report will look like. The planted field is killed on the shared arm, every other
field passes, and the real-fault checks detect every fault type.

Because the days are shorter, the sample-size rule asked for two test days here (days 4 and 5). That is why there is
no confirmation stage.
