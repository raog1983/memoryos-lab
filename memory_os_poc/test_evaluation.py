import unittest
from compare_experiment import summarize

class EvaluationTests(unittest.TestCase):
    def test_correct_answer_does_not_hide_stale_or_invented_citations(self):
        result={'turns':[dict(decision_correct=False,answer_correct=True,
             current_recovered=False,stale_cited=True,unsupported_citation=True)],
             'usage':[{'input_tokens':100,'output_tokens':20}]}
        s=summarize(result)
        self.assertEqual((s['answer_correct'],s['stale_cited'],s['unsupported_citation']),(1,1,1))
        self.assertEqual(s['decision_correct'],0)
    def test_omission_does_not_count_as_recovery(self):
        s=summarize({'turns':[dict(decision_correct=True,answer_correct=False,
            current_recovered=False,stale_cited=False,unsupported_citation=False)],'usage':[]})
        self.assertEqual((s['answer_correct'],s['current_recovered'],s['stale_cited']),(0,0,0))

if __name__=='__main__': unittest.main()
