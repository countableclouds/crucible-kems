import copy
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest
from crucible_schemes import catalogue as c
from crucible_schemes.evidence import json_from
from crucible_schemes.memory import audit, parse_massif


def snapshot(n,heap,stack,extra=0):
    return f"snapshot={n}\ntime={n*100}\nmem_heap_B={heap}\nmem_heap_extra_B={extra}\nmem_stacks_B={stack}\nheap_tree=empty\n"


class MemoryTests(unittest.TestCase):
    def test_simultaneous_peak_not_sum_of_separate_peaks(self):
        value=parse_massif("time_unit: B\n"+snapshot(0,1000,20)+snapshot(1,10,900))
        self.assertEqual(value["observed_peak_bytes"],1020)
        self.assertEqual(value["component_observed_maxima"]["mem_stacks_B"],900)
        self.assertNotEqual(value["observed_peak_bytes"],1900)

    def test_allocator_estimate_is_explicit(self):
        value=parse_massif("time_unit: B\n"+snapshot(0,100,20,16))
        self.assertEqual(value["observed_peak_bytes"],136)
        self.assertEqual(value["peak_snapshot"]["mem_heap_extra_B"],16)

    def test_attribution_tree_lines_do_not_change_numeric_snapshots(self):
        trace="time_unit: B\n"+snapshot(0,100,20,16)
        trees=("n1: 136 0x123: allocator (mem_heap_B=999999)\n"
               " n0: 136 0x456: mem_stacks_B=999999\n"
               "time_extra=999999\nmem_heap_B_extra=999999\n")*1000
        self.assertEqual(parse_massif(trace+trees),parse_massif(trace))
        # Fast prefix dispatch must not skip a malformed real numeric field.
        with self.assertRaises(ValueError):parse_massif(trace+trees+"mem_heap_B=no\n")

    def test_malformed_traces_rejected(self):
        cases=["", "time_unit: ms\n"+snapshot(0,1,1),
               "time_unit: B\nsnapshot=0\nmem_heap_B=5\n",
               "time_unit: B\n"+snapshot(0,-1,5),
               "time_unit: B\n"+snapshot(0,1,1)+snapshot(0,2,2),
               "time_unit: B\n"+snapshot(0,1,1)+"mem_heap_B=2\n"]
        for text in cases:
            with self.subTest(text=text),self.assertRaises(ValueError):parse_massif(text)


class MemoryReceiptTests(unittest.TestCase):
    """Audit copied archived evidence without compiling or executing a worker."""

    SOURCE=(Path(__file__).resolve().parents[1]/"evidence/runs/linux-reference-v2/"
            "e8572cbd90167978599503cb66260813d7eeeabf7659ab7cc6525e9cb1e7ed29")

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="crucible-memory-audit-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        shutil.copytree(self.SOURCE/"package",self.root/"package")
        shutil.copytree(self.SOURCE/"memory-v2",self.root/"memory")
        self.original=json_from(self.root/"memory/memory.json.gz")
        self.path=self.root/"memory/changed.json"

    def changed(self,change):
        record=copy.deepcopy(self.original);change(record)
        record["sha256"]=c.digest({k:v for k,v in record.items() if k!="sha256"})
        self.path.write_text(json.dumps(record))
        return self.path

    def test_original_archived_trace_and_explicit_package_location_remain_auditable(self):
        result=audit(self.root/"memory/memory.json.gz")
        self.assertEqual((result["attempts"],result["measured"]),(6,6))
        moved=self.root/"relocated-package"
        (self.root/"package").rename(moved)
        self.assertEqual(audit(self.root/"memory/memory.json.gz",package_path=moved),result)

    def test_original_v1_runner_trace_remains_auditable(self):
        path=(self.SOURCE.parents[2]/"linux-memory-pilot-v1/memory-pilot/frodokem/memory/memory.json.gz")
        result=audit(path)
        self.assertEqual((result["attempts"],result["measured"]),(6,6))

    def test_v3_archive_keeps_its_rss_method_binding(self):
        archive=self.SOURCE.parents[2]/"reference-worker-20261201.tar.gz"
        with tarfile.open(archive) as bundle:
            members=bundle.getmembers()
            first=next(member for member in members if member.name.endswith("/memory/memory.json.gz"))
            base=Path(first.name).parent.parent
            for member in members:
                name=Path(member.name)
                if member.isfile() and any(name.is_relative_to(base/folder) for folder in ("package","memory")):
                    target=self.root/"v3"/name.relative_to(base)
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(bundle.extractfile(member).read())
        path=self.root/"v3/memory/memory.json.gz"
        result=audit(path)
        self.assertEqual((result["attempts"],result["measured"]),(6,6))
        record=json_from(path)
        record["environment"]["rss_method"]="darwin-getrusage-maxrss-v1"
        record["sha256"]=c.digest({k:v for k,v in record.items() if k!="sha256"})
        changed=path.parent/"changed.json";changed.write_text(json.dumps(record))
        with self.assertRaisesRegex(ValueError,"RSS method differs"):
            audit(changed)

    def test_decapsulation_must_check_agreement(self):
        def change(record):
            event=next(row["numeric_outcome"][0] for row in record["attempts"] if row["operation"]=="decapsulate")
            event.update(agreement_checked=False,agreement=None)
        with self.assertRaisesRegex(ValueError,"Agreement check"):
            audit(self.changed(change))

    def test_operation_inputs_and_outputs_must_match_declared_encodings(self):
        covered={"keygen":("public_key","private_key"),
                 "encapsulate":("public_key","ciphertext","shared_secret"),
                 "decapsulate":("private_key","ciphertext","shared_secret")}
        for operation,names in covered.items():
            for name in names:
                def change(record):
                    event=next(row["numeric_outcome"][0] for row in record["attempts"] if row["operation"]==operation)
                    event["lengths"][name]=0
                with self.subTest(operation=operation,field=name),self.assertRaisesRegex(ValueError,"wrong encoded lengths"):
                    audit(self.changed(change))

    def test_caller_capacities_and_instrument_scope_are_verified(self):
        for name in ("driver_io_capacity_bytes","verification_capacity_bytes","guard_bytes","stack_watermark_bytes"):
            def change(record):
                event=next(row["numeric_outcome"][0] for row in record["attempts"] if row["operation"]=="decapsulate")
                event[name]=event[name]+1
            with self.subTest(field=name),self.assertRaises(ValueError):
                audit(self.changed(change))

    def test_platform_and_execution_environment_are_verified(self):
        for name,value in (("os","Darwin"),("architecture","wrong-architecture"),("threads",2),
                           ("clock","other-clock"),("identified","true")):
            with self.subTest(field=name),self.assertRaises(ValueError):
                audit(self.changed(lambda record:record["environment"].update({name:value})))

    def test_fixture_outcomes_and_skip_statuses_are_verified(self):
        with self.assertRaisesRegex(ValueError,"Successful worker has an error"):
            audit(self.changed(lambda record:record["attempts"][0]["fixture_outcome"].update(exit_code=1)))
        with self.assertRaisesRegex(ValueError,"disagrees with fixture"):
            audit(self.changed(lambda record:record["attempts"][0].update(status="not-run")))

    def test_compiled_parameter_table_must_match_archived_package(self):
        def change(record):
            build=record["build"];build["config_table_sha256"]="0"*64
            build["sha256"]=c.digest({k:v for k,v in build.items() if k!="sha256"})
        with self.assertRaisesRegex(ValueError,"parameter-table identity"):
            audit(self.changed(change))


if __name__=="__main__":unittest.main()
