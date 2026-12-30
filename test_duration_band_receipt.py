import json
import itertools
from fractions import Fraction
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from duration_band_receipt import SCHEMA,sha,exact,review


def raw(rows):return json.dumps({"schema":SCHEMA,"rows":rows},sort_keys=True).encode()


class DurationBandTests(unittest.TestCase):
    def test_independent_integer_threshold_oracle(self):
        for n,m,r,a in itertools.product(range(-24,25),range(-28,29),[0,1,5,9,10],[0,1,3,10]):
            # Independent common-denominator cross multiplication.
            want=abs(n-m)*10<=max(abs(n)*r,a)
            self.assertEqual(exact(n,m,Fraction(r,10),Fraction(a,10)),want)
        self.assertFalse(exact(600,601,Fraction(1,1000),Fraction(0)))
        self.assertTrue(exact(-1000,-999,Fraction(1,1000),Fraction(0)))
        self.assertFalse(exact(2**63-1,2**63-2,Fraction(0),Fraction(9,10)))

    def test_cli_pin_and_position(self):
        a=raw([{"id":"short","expected_us":"600","rel":"0.001","abs_us":"0"},{"id":"long","expected_us":"1000","rel":"0.001","abs_us":"0"}])
        pin=sha(a)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"approved";q=Path(d)/"observed";p.write_bytes(a)
            for vals,code in (([{"id":"long","actual_us":"1001"},{"id":"short","actual_us":"600"}],0),
                ([{"id":"short","actual_us":"601"},{"id":"long","actual_us":"1001"}],1),
                ([{"id":"short","actual_us":"600"}],1),([{"id":"short","actual_us":600}],2)):
                q.write_bytes(raw(vals));r=subprocess.run([sys.executable,"-S","-B","-m","duration_band_receipt",str(p),str(q),"--require-approved-sha256",pin],capture_output=True)
                self.assertEqual(r.returncode,code)
                if code==1:self.assertEqual(len(json.loads(r.stdout)["rejected"]),1)
            with self.assertRaises(ValueError):review(a,q.read_bytes(),"0"*64)

    def test_large_varied_bands_and_late_rows_against_decimal_oracle(self):
        from decimal import Decimal,localcontext
        import random
        rng=random.Random(42)
        for n in (1,256,257,4096):
            approved=[];observed=[];wanted=[]
            for i in range(n):
                ref=rng.choice([-(2**63),2**63-1,-100,0,100,rng.randrange(-100000,100000)])
                actual=min(2**63-1,max(-(2**63),ref+rng.randrange(-10,11)))
                rel=rng.choice(["0","0.000000000000000001","0.1",f"0.{i+100000}"])
                absolute=rng.choice(["0","0.9","1.0","5.5","9999999999999999999"])
                approved.append({"id":str(i),"expected_us":str(ref),"rel":rel,"abs_us":absolute})
                if i%17==4:
                    wanted.append({"approved_ordinal":i,"reason":"missing"})
                    continue
                observed.append({"id":str(i),"actual_us":str(actual)})
                with localcontext() as ctx:
                    ctx.prec=80
                    limit=max(abs(Decimal(ref))*Decimal(rel),Decimal(absolute))
                    if abs(Decimal(actual)-Decimal(ref))>limit:
                        wanted.append({"approved_ordinal":i,"reason":"outside_band"})
            observed.reverse()
            observed.append({"id":"extra","actual_us":"0"})
            a,b=raw(approved),raw(observed)
            result=review(a,b,sha(a))
            self.assertEqual(result["rejected"],wanted)
            self.assertEqual(result["unexpected_rows"],1)
            self.assertEqual(result["approved_rows"],n)
            self.assertEqual(result["observed_rows"],len(observed))
            self.assertFalse(result["matched"])
            bad=approved.copy();bad[-1]={**bad[-1],"rel":[]}
            a=raw(bad)
            with self.assertRaises(ValueError):review(a,b,sha(a))
            bad=observed+[{"id":"late","actual_us":"99999999999999999999"}]
            a=raw(approved)
            with self.assertRaises(ValueError):review(a,raw(bad),sha(a))
