"""Extra measurements for the December 22 review (review_plan.md): where the defender stood, how she
was moving, who she left, how the rest of the defense moved, and where the ball was before and
after.

Usage: .venv/bin/python scripts/11_details.py   (after 06; reads the tracking files again)
Writes data/processed/details.parquet (single passes, git-ignored). passes.parquet stays as it is.
"""

import _path  # noqa: F401

from csas import measure


def main() -> None:
    passes = measure.load(measure.PASSES)
    details = measure.measure_details(passes)
    measure.save(details, measure.DETAILS)
    before, after = (details[column].notna().mean() for column in ("ball_b5", "ball_a5"))
    print(
        f"{passes['match_id'].nunique()} matches, {len(details)} passes; "
        f"ball seen 5 s before {before:.0%}, 5 s after {after:.0%}"
    )


if __name__ == "__main__":
    main()
