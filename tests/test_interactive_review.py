from services.evaluation_service import assess


class Row:
    def __init__(self, **values):
        self.id = "row"
        self.__dict__.update(values)


def _score(understanding, passed):
    qa = Row(status="passed", result={"verdict": "passed", "findings": [{"criterion": "c", "status": "met"}],
                                      "interview": {"score": understanding, "passed": passed}})
    review = Row(verdict="approved", findings={})
    return assess(qa, review)["aggregate"]


def test_qa_answers_change_the_final_score():
    assert _score(100, True) > _score(60, True) > _score(10, False)
