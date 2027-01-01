"""Read-only exact word ledger from trusted saved completed Gemini response JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import re

LIMIT=16*1024*1024
OFFSET=re.compile(r"(0|[1-9][0-9]{0,9})(?:\.([0-9]{1,9}))?s\Z")

def pairs(items):
    out={}
    for k,v in items:
        if k in out:raise ValueError("duplicate JSON key")
        out[k]=v
    return out

def nanos(s):
    if type(s) is not str:raise ValueError("exact seconds duration required")
    m=OFFSET.fullmatch(s)
    if not m:raise ValueError("exact nonnegative seconds duration required")
    return int(m[1])*10**9+int((m[2] or "").ljust(9,"0"))

def optional_str(v):
    if v is not None and type(v) is not str:raise ValueError("optional string required")
    return v

def ledger(raw,pin):
    if len(raw)>LIMIT or hashlib.sha256(raw).hexdigest()!=pin:raise ValueError("source pin or budget")
    data=json.loads(raw,object_pairs_hook=pairs)
    if type(data) is not dict or data.get("status")!="completed" or type(data.get("steps")) is not list:
        raise ValueError("completed interaction required")
    rows=[]
    for si,step in enumerate(data["steps"]):
        if type(step) is not dict:raise ValueError("step object required")
        if step.get("type")!="model_output":continue
        if type(step.get("content")) is not list:raise ValueError("content array required")
        for ci,block in enumerate(step["content"]):
            if type(block) is not dict:raise ValueError("content object required")
            if block.get("type")!="text":continue
            text=block.get("text")
            if type(text) is not str or type(block.get("annotations",[])) is not list:raise ValueError("text annotations required")
            encoded=text.encode("utf-8")
            for ai,ann in enumerate(block.get("annotations",[])):
                if type(ann) is not dict:raise ValueError("annotation object required")
                if ann.get("type")!="word_info":continue
                word=ann.get("text")
                if type(word) is not str or not word.strip():raise ValueError("word text required")
                start,end=ann.get("start_offset"),ann.get("end_offset")
                a,b=nanos(start),nanos(end)
                if b<a:raise ValueError("reversed timestamp")
                left,right=ann.get("start_index"),ann.get("end_index")
                span=None
                if (left,right)!=(None,None):
                    if type(left) is not int or type(right) is not int or not 0<=left<=right<=len(encoded):raise ValueError("byte span unavailable")
                    try:
                        encoded[:left].decode("utf-8");span=encoded[left:right].decode("utf-8");encoded[right:].decode("utf-8")
                    except UnicodeError as e:raise ValueError("byte span splits UTF-8") from e
                if len(rows)>=100000:raise ValueError("word budget exceeded")
                rows.append({"step":si,"content":ci,"annotation":ai,"text":word,
                             "start_offset":start,"end_offset":end,"start_ns":a,"end_ns":b,
                             "speaker":optional_str(ann.get("speaker")),"language_code":optional_str(ann.get("language_code")),
                             "start_index":left,"end_index":right,"span_text":span})
    if not rows:raise ValueError("no word annotations")
    return {"status":"complete","source_sha256":pin,"word_count":len(rows),"words":rows,
            "scope":"saved annotations only; not independent speech recognition, caption timing correctness or actual media duration"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path);p.add_argument("--require-source-sha256",required=True);a=p.parse_args()
    try:
        with a.source.open("rb") as f:r=ledger(f.read(LIMIT+1),a.require_source_sha256)
    except (OSError,ValueError,UnicodeError,TypeError,KeyError,RecursionError,OverflowError):
        print(json.dumps({"status":"unavailable"}));return 2
    print(json.dumps(r,sort_keys=True,ensure_ascii=True));return 0

if __name__=="__main__":raise SystemExit(main())
