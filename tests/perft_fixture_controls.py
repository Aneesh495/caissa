"""Frozen perft cohort must be validated before invoking any engine."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from tools.check_perft import validate_fixture, verify_positions

ROOT=Path(__file__).resolve().parents[1]

class PerftFixtureControls(unittest.TestCase):
    def test_frozen_cohort_rejects_vacuous_duplicate_and_malformed_rows(self):
        data=json.loads((ROOT/"config/perft.json").read_text())
        self.assertEqual(len(validate_fixture(data)),20)
        for rows in ([],data["positions"][:-1],data["positions"]+[data["positions"][0]],
                     [data["positions"][0]]*20):
            with self.subTest(n=len(rows)),self.assertRaises(ValueError):
                validate_fixture(data|{"positions":rows})
        for changes in ({"nodes":True},{"depth":0},{"chess960":"false"},{"fen":""}):
            invalid=copy.deepcopy(data)
            invalid["positions"][0].update(changes)
            with self.assertRaises(ValueError):validate_fixture(invalid)

    def test_frozen_cohort_rejects_duplicate_positions_under_distinct_ids(self):
        data=json.loads((ROOT/"config/perft.json").read_text())
        duplicate=copy.deepcopy(data)
        first=duplicate["positions"][0]
        second=duplicate["positions"][1]
        # A different label, clock and search depth do not create a new
        # chess position for move-generation perft.
        second.update({key:first[key] for key in ("fen","chess960","nodes")})
        second["fen"]="   ".join(first["fen"].split()[:4]+["12","30"])
        second["depth"]=1
        self.assertNotEqual(first["id"],second["id"])
        with patch("tools.check_perft.subprocess.run") as run:
            with self.assertRaises(ValueError):
                verify_positions("engine",duplicate)
            run.assert_not_called()
        # Split an empty rank and reorder castling letters; neither changes
        # the board state. Distinct variants remain independently supported.
        second["fen"]=first["fen"].replace("/8/","/44/",1).replace(" KQkq "," qkQK ")
        with self.assertRaises(ValueError):
            validate_fixture(duplicate)

    def test_never_runs_engine_for_invalid_cohort(self):
        with patch("tools.check_perft.subprocess.run") as run:
            with self.assertRaises(ValueError):verify_positions("engine",{"positions":[]})
            run.assert_not_called()

    def test_counts_only_executed_positions_and_checks_variant(self):
        from subprocess import CompletedProcess
        data=json.loads((ROOT/"config/perft.json").read_text())
        results=[CompletedProcess([],0,str(row["nodes"]), "") for row in data["positions"]]
        with patch("tools.check_perft.subprocess.run",side_effect=results) as run:
            result=verify_positions("engine",data)
            self.assertEqual(result["positions"],len(results))
            for call,row in zip(run.call_args_list,data["positions"]):
                args=call.args[0]
                self.assertEqual(args,["engine","--perft",str(row["depth"]),row["fen"]]+(["960"] if row["chess960"] else []))
        with patch("tools.check_perft.subprocess.run",return_value=CompletedProcess([],0,"-1","")):
            with self.assertRaises(ValueError):verify_positions("engine",data)

if __name__=="__main__":unittest.main()
