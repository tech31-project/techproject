"""DNA composition and educational sequence comparison helpers."""
from typing import Dict, List
from validators import clean_sequence

COMP = str.maketrans("ATGC", "TACG")

def analyze(sequence: str) -> Dict[str, object]:
    seq = clean_sequence(sequence)
    counts = {base: seq.count(base) for base in "ATGC"}
    length = len(seq)
    return {"sequence": seq, "length": length, "counts": counts,
            "GC %": 100*(counts["G"]+counts["C"])/length,
            "AT %": 100*(counts["A"]+counts["T"])/length,
            "complement": seq.translate(COMP),
            "reverse_complement": seq.translate(COMP)[::-1]}

def compare(reference: str, sample: str) -> List[Dict[str, object]]:
    """Global edit alignment; reports substitutions, insertions and deletions."""
    a, b = clean_sequence(reference), clean_sequence(sample)
    rows, cols = len(a)+1, len(b)+1
    dp = [[0]*cols for _ in range(rows)]
    back = [[""]*cols for _ in range(rows)]
    for i in range(1, rows): dp[i][0], back[i][0] = i, "D"
    for j in range(1, cols): dp[0][j], back[0][j] = j, "I"
    for i in range(1, rows):
        for j in range(1, cols):
            options = [(dp[i-1][j-1]+(a[i-1]!=b[j-1]), "M" if a[i-1]==b[j-1] else "S"),
                       (dp[i-1][j]+1, "D"), (dp[i][j-1]+1, "I")]
            dp[i][j], back[i][j] = min(options, key=lambda x:x[0])
    edits=[]; i,j=len(a),len(b)
    while i or j:
        op=back[i][j]
        if op=="M": i-=1;j-=1
        elif op=="S": edits.append({"type":"Substitution","reference_position":i,"sample_position":j,"reference":a[i-1],"sample":b[j-1]});i-=1;j-=1
        elif op=="D": edits.append({"type":"Deletion","reference_position":i,"sample_position":j,"reference":a[i-1],"sample":"-"});i-=1
        else: edits.append({"type":"Insertion","reference_position":i,"sample_position":j,"reference":"-","sample":b[j-1]});j-=1
    return list(reversed(edits))
