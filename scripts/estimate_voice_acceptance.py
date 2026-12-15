"""Calculate a reviewable live-test envelope; does not call any provider."""

import argparse
import json
from pathlib import Path


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--stt-hour',type=float)
    parser.add_argument('--tts-million-chars',type=float)
    parser.add_argument('--llm-million-input',type=float)
    parser.add_argument('--llm-million-output',type=float)
    parser.add_argument('--map-request',type=float)
    args=parser.parse_args()
    # 24 cases x two revisions x cold/warm x (one + four sessions), each 15s input,
    # 1200 output characters, 3500/500 LLM tokens and at most six map calls.
    turns=24*2*2*(1+4)
    usage={'turns':turns,'stt_hours':turns*15/3600,'tts_characters':turns*1200,
           'llm_input_tokens':turns*3500,'llm_output_tokens':turns*500,'map_requests':turns*6}
    rates=[args.stt_hour,args.tts_million_chars,args.llm_million_input,args.llm_million_output,args.map_request]
    if any(rate is not None and rate<0 for rate in rates):
        parser.error('Rates must be non-negative and in the same currency')
    total=None if any(rate is None for rate in rates) else round(1.25*(usage['stt_hours']*rates[0]+usage['tts_characters']/1e6*rates[1]+usage['llm_input_tokens']/1e6*rates[2]+usage['llm_output_tokens']/1e6*rates[3]+usage['map_requests']*rates[4]),4)
    result={'status':'pending_customer_budget_approval','usage_envelope':usage,'reserve_multiplier':1.25,
            'rates':dict(zip(['stt_hour','tts_million_chars','llm_million_input','llm_million_output','map_request'],rates)),
            'estimated_total':total,'notes':'Use deployment billing rates/region/currency; no free-tier assumption. This calculator never authorizes or starts live calls.'}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))


if __name__=='__main__':
    main()
