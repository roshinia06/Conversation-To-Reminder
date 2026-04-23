import dateparser
import re

print("Testing whole sentence:")
sentence = "Call Roshni at 9.05 am today"
parsed = dateparser.parse(sentence)
print("Result:", parsed)

print("Testing regex without dot:")
time_patterns_old = [
    r'\b(?:at\s+)?(?:by\s+)?\d+(?::\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?\s+(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
    r'\b(?:at|by)\s+\d+(?::\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?(?:\b|\s|$)'
]
for pat in time_patterns_old:
    m = re.search(pat, 'Call Roshni at 9.05 am today', re.IGNORECASE)
    print("Old Regex Match:", m.group() if m else None)

print("Testing regex with dot:")
time_patterns_new = [
    r'\b(?:at\s+)?(?:by\s+)?\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?\s+(?:today|tomorrow|tonight|monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b',
    r'\b(?:at|by)\s+\d+(?:[:.]\d+)?\s*(?:a\.?m\.?|p\.?m\.?)?(?:\b|\s|$)'
]
for pat in time_patterns_new:
    m = re.search(pat, 'Call Roshni at 9.05 am today', re.IGNORECASE)
    print("New Regex Match:", m.group() if m else None)

if m:
    parsed_new = dateparser.parse(m.group())
    print("New Parsed:", parsed_new)
