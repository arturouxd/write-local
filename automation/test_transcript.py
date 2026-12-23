import unittest
from transcript import parse_cues,inspect_transcript,discovery_queries
T={"id":"x","expression":"chendo","city":"Cuenca","creator_family":"Radio Test","url":"https://example.org/cap.vtt","date":"2026-01-01","source_type":"radio_transcript","register":"informal","rights":"aggregate-only","split":"research","rights_decision":{"status":"cleared","aggregate_research_use":True,"rights_ref":"https://example.org/terms","consent_basis":"synthetic_test","checked_on":"2026-12-23","checked_by":"test","expires_on":"2027-12-23","revoked":False}}
class Tst(unittest.TestCase):
 def test_vtt_natural_qualifying(self):
  o,r=inspect_transcript(T,"WEBVTT\n\n00:01:02.000 --> 00:01:05.000\nOye, eso es chendo, no te creo.\n",set())
  self.assertEqual(len(o),1);self.assertTrue(o[0]["qualifying_strand"]);self.assertEqual(o[0]["locator"],"t=00:01:02")
  self.assertNotIn("Oye",str(o))
 def test_mention_not_qualifying(self):
  o,_=inspect_transcript(T,"00:00:10,000 --> 00:00:12,000\nChendo significa mentira en Cuenca.\n",set())
  self.assertFalse(o[0]["qualifying_strand"]);self.assertFalse(o[0]["explicit_natural"])
 def test_counter(self):
  o,_=inspect_transcript(T,'<text start="5">ya no se usa chendo</text>',set())
  self.assertEqual(o[0]["context"],"counter_evidence")
 def test_undated_not_qualifying(self):
  o,_=inspect_transcript(dict(T,date=None),"[00:03] eso es chendo pues",set())
  self.assertFalse(o[0]["qualifying_strand"])
 def test_blind_or_duplicate_rejected(self):
  o,r=inspect_transcript(T,"[00:03] eso es chendo",{("chendo","cuenca","radio-test")})
  self.assertEqual(o,[])
 def test_queries_variants_city_scope_hashtag(self):
  q=discovery_queries("Mendoza","pandito");self.assertTrue(any("pandita" in x for x in q));self.assertTrue(any("#Mendoza" in x for x in q));self.assertFalse(any("Godoy Cruz" in x for x in q))
  q2=discovery_queries("Mendoza","pandito",neighborhood="Godoy Cruz");self.assertTrue(any("Godoy Cruz" in x for x in q2))
 def test_parse_srt(self): self.assertEqual(parse_cues("00:00:01,500 --> 00:00:02,000\nhola")[0][0],1.5)
if __name__=="__main__":unittest.main()
