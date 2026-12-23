"""Where do I stand: marks so far, and the FAT marks needed for each grade."""

from app.kernel import grading


def where_do_i_stand(cat1, cat2, da, lab, lab_share, cutoffs):
    """Return the total earned before the FAT and the FAT needed per grade.

    Why the cutoffs are an input: they can come from the student's real class
    stats or from Sigma's prediction, and this part does not care which.
    """
    theory_so_far = grading.theory_total(cat1, cat2, da, fat=0)
    lab_passed = grading.lab_passed(lab, lab_share)
    if lab_passed:
        fat_needed = grading.fat_needed(cat1, cat2, da, lab, lab_share, cutoffs)
    else:
        # A failed lab fails the course, so no FAT mark can reach any grade.
        fat_needed = {grade: None for grade in grading.GRADES}
    return {
        "current_total": round(grading.final_total(theory_so_far, lab, lab_share), 2),
        "cutoffs": cutoffs,
        "fat_needed": fat_needed,
        "lab_passed": lab_passed,
        "theory_percent": round(100 * (1 - lab_share)),
        "lab_percent": round(100 * lab_share),
    }
