"""Drive production transcript/delivery logic without audio devices or timers."""
from types import SimpleNamespace


def collect_segments(runner,segments):
    from src.services.voice_controller import VoiceController
    events=[]
    controller=VoiceController(SimpleNamespace(),runner,events.append)
    controller.user_speaking=True
    controller.pending_action=runner.voice_snapshot().get('last_bot_action') or {}
    # Timers are explicitly supplied by scenario events. Close unstarted timer
    # coroutines so no wall-clock scheduling or background task leaks occur.
    def no_timer(coroutine): coroutine.close()
    controller.spawn=no_timer
    controller._schedule_endpoint=lambda:None
    for segment in segments:
        if set(segment)-{'text','final','id'}: raise ValueError('Unknown transcript segment fields')
        controller.on_transcript(segment['text'],segment['final'],segment.get('id'))
    return {'final_text':' '.join(controller.final_parts),'partial':controller.partial,
            'final_count':len(controller.final_parts),'events':events}


def delivery_ack(response_id,ack):
    from src.services.output_delivery import OutputDelivery
    delivery=OutputDelivery(required=True)
    delivery.output_state(True)
    ticket=delivery.start(response_id,'synthetic-segment')
    delivery.finish()
    if ack is True: delivery.acknowledge({**ticket,'available':True})
    elif ack=='stale': delivery.acknowledge({**ticket,'response_id':'old-response','available':True})
    return delivery.eligible
