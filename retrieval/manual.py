"""Frozen Mica manual identity and bounded glossary semantics."""

DEFINITION = "sensor offset: the reading shown when the vane rests at zero."


def manual_revision(body, edition):
    matches = [rev for rev in body["revisions"]
               if rev["document"] == "mica-vane" and rev["edition"] == edition]
    if len(matches) != 1 or matches[0]["file"] != f"mica-{edition}.pdf":
        raise ValueError(f"Expected one exact manual for {edition}")
    return matches[0]["revision_id"]
