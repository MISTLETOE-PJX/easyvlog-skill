"""Mark local word timestamps worth reviewing before making a speech cut."""

import argparse
import json
import math
from pathlib import Path
import re


def speech_candidates(words, pause_seconds=1.2, confidence=.5):
    candidates = []
    previous_end = None
    for index, word in enumerate(words):
        start, end = float(word['start']), float(word['end'])
        if not math.isfinite(start) or not math.isfinite(end) or not 0 <= start <= end:
            raise ValueError(f'第 {index + 1} 项词时间无效。')
        text = str(word['word'])
        if previous_end is not None and start - previous_end >= pause_seconds:
            candidates.append({'kind': '语音时间戳空档', 'start': previous_end, 'end': start})
        previous_end = max(end, previous_end if previous_end is not None else end)
        if 'probability' in word and float(word['probability']) < confidence:
            candidates.append({'kind': '识别把握较低', 'start': start, 'end': end, 'text': text})

    normalized = [re.sub(r'\W+', '', str(word['word']).casefold()) for word in words]
    index = 0
    while index < len(words):
        for size in (4, 3, 2, 1):
            if index + 2 * size > len(words):
                continue
            phrase = normalized[index:index + size]
            repeat = normalized[index + size:index + 2 * size]
            left, right = words[index + size - 1], words[index + size]
            if phrase == repeat and all(phrase) and len(''.join(phrase)) >= 2 and float(right['start']) - float(left['end']) <= 1.2:
                candidates.append({'kind': '相邻重复表达', 'start': float(words[index]['start']),
                                   'end': float(words[index + 2 * size - 1]['end']), 'text': ''.join(phrase)})
                index += 2 * size
                break
        else:
            index += 1
    return sorted(candidates, key=lambda item: item['start'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--words', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = json.loads(args.words.read_text(encoding='utf-8'))
    words = data['words']
    candidates = speech_candidates(words)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as file:
        json.dump({'word_count': len(words), 'candidates': candidates,
                   'note': '候选需结合原声和画面判断。语音空档可能包含动作，重复表达也可能是有意强调。'},
                  file, ensure_ascii=False, indent=2)
    print(f'{len(words)} 个词，{len(candidates)} 个待复核位置')


if __name__ == '__main__':
    main()
