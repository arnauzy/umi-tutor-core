"""Run a completely synthetic lesson; no child or textbook records are needed."""
from umi_core import TutorEngine

def main():
    tutor = TutorEngine()
    task = {"id": "demo-exercise", "subject": "Математика",
            "topic": "Addition of whole numbers", "grade": 3}
    session, error = tutor.create("demo-family", "demo-learner", task, 1, "1")
    if error:
        raise RuntimeError(error)
    sid = session["session_id"]
    print("Synthetic prompt: There are 12 pencils and 7 more arrive. How many in all?")
    for action, answer in [
        ("answer", "Узнать количество карандашей"),
        ("hint", ""),
        ("answer", "Известны 12 и 7 карандашей"),
        ("answer", "Нужно сложить"),
        ("answer", "Проверить вычитанием"),
    ]:
        current = tutor.get("demo-family", "demo-learner", sid)
        print("Tutor:", current["question"])
        result, error = tutor.turn("demo-family", "demo-learner", sid, action, answer)
        if error:
            raise RuntimeError(error)
        print("Feedback:", result["feedback"], "(" + result["evaluation"] + ")")
    assert result["session"]["done"]
    print("Lesson complete. No answer was automatically graded.")
    tutor.clear_family("demo-family")

if __name__ == "__main__":
    main()
