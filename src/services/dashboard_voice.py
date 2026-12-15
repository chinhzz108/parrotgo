"""LiveKit dashboard adapter: fences bot turns before durable takeover ACK."""
import asyncio
import json
import logging
import time
import uuid
import wave
from pathlib import Path

from src.db.dashboard_store import DashboardConflict, DashboardStore
from src.config import settings

logger = logging.getLogger(__name__)


async def wait_for_customer(ctx, store, call_id, identity):
    """A cancelled room must not keep a worker waiting for a customer forever."""
    waiting = asyncio.create_task(ctx.wait_for_participant(identity=identity))
    try:
        while True:
            call = await asyncio.to_thread(store.detail, call_id)
            if call['lifecycle'] == 'ended':
                return None
            done, _ = await asyncio.wait({waiting}, timeout=.1)
            if done:
                participant = waiting.result()
                # Recheck after the join: cancellation and join may complete together.
                call = await asyncio.to_thread(store.detail, call_id)
                return None if call['lifecycle'] == 'ended' else participant
    finally:
        if not waiting.done():
            waiting.cancel()
        await asyncio.gather(waiting, return_exceptions=True)


class DashboardVoice:
    def __init__(self, ctx, store, call_id, session, controller, runner, customer):
        self.ctx, self.store, self.call_id = ctx, store, call_id
        self.session, self.controller, self.runner = session, controller, runner
        self.customer = customer
        self.detached = False
        self.started_bot = False
        self.tasks = set()
        self.track_tasks = {}
        self.hold_task = None
        self.operator_connected = False
        self.operator_identity = None
        self.last_snapshot = None
        self.stopping = False
        self.authorized_identity = None
        self.wakeup = asyncio.Event()
        self.redis = None
        self.redis_group = 'room:' + ctx.room.name
        self.redis_pending = []
        self.monitor_permissions = set()
        self.last_admin_tick = 0

    async def reconcile_monitors(self):
        if not any(peer.identity.startswith('monitor-') for peer in self.ctx.room.remote_participants.values()):
            return
        from livekit import api
        from src.services.dashboard_admin import AdminService
        service = AdminService(self.store)
        active, _ = await asyncio.to_thread(service.reconcile_monitors, self.call_id)
        grants = {'monitor-'+row['monitor_id']: row for row in active if row['room_name']==self.ctx.room.name}
        async with api.LiveKitAPI() as client:
            for peer in list(self.ctx.room.remote_participants.values()):
                if not peer.identity.startswith('monitor-'):
                    continue
                if peer.identity not in grants:
                    try:
                        await client.room.remove_participant(api.RoomParticipantIdentity(room=self.ctx.room.name,identity=peer.identity))
                    except api.TwirpError as exc:
                        if exc.code != 'not_found':
                            raise
                    self.monitor_permissions.discard(peer.identity)
                elif peer.identity not in self.monitor_permissions:
                    await client.room.update_participant(api.UpdateParticipantRequest(room=self.ctx.room.name,identity=peer.identity,
                        permission=api.ParticipantPermission(can_publish=False,can_subscribe=True,can_publish_data=False)))
                    self.monitor_permissions.add(peer.identity)
                    def ack(monitor_id):
                        with self.store._connection(write=True) as conn:
                            conn.execute('UPDATE dashboard_monitors SET acknowledged_at=? WHERE monitor_id=? AND stopped_at IS NULL', (self.store.clock(),monitor_id))
                    await asyncio.to_thread(ack,grants[peer.identity]['monitor_id'])

    async def consume(self):
        from redis.asyncio import Redis
        from redis.exceptions import ResponseError
        self.redis = Redis.from_url(settings.REDIS_URL, decode_responses=True)
        initialized = False
        while True:
            try:
                if not initialized:
                    try:
                        await self.redis.xgroup_create('parrotgo:dashboard', self.redis_group, id='0', mkstream=True)
                    except ResponseError as exc:
                        if 'BUSYGROUP' not in str(exc):
                            raise
                    initialized = True
                # Reclaim pending messages from interrupted consumers before reading new work.
                claimed = await self.redis.xautoclaim('parrotgo:dashboard',self.redis_group,'worker',min_idle_time=1000,start_id='0-0',count=100)
                messages = claimed[1]
                if not messages:
                    batches = await self.redis.xreadgroup(self.redis_group,'worker',{'parrotgo:dashboard':'>'},count=100,block=500)
                    messages = [item for _, items in batches for item in items]
                for message_id, fields in messages:
                    if fields.get('call_id') == self.call_id:
                        self.redis_pending.append(message_id)
                        self.wakeup.set()
                    else:
                        await self.redis.xack('parrotgo:dashboard',self.redis_group,message_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning('Dashboard Redis consumer unavailable; durable reconciliation continues')
                await asyncio.sleep(2)

    def spawn(self, coro):
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return task

    async def detach_bot(self):
        if self.detached:
            return
        self.detached = True
        # invalidate_voice_turn linearizes with the existing runner commit lock.
        await asyncio.to_thread(self.runner.invalidate_voice_turn)
        await self.controller.aclose()
        if self.started_bot:
            self.session.input.set_audio_enabled(False)
            await self.session.interrupt(force=True)
            if self.session.output.audio:
                self.session.output.set_audio_enabled(False)
        for participant in self.ctx.room.remote_participants.values():
            for publication in participant.track_publications.values():
                if publication.track:
                    self.subscribe(publication.track, publication, participant)

    def subscribe(self, track, publication, participant):
        from livekit import rtc
        if not self.detached or track.kind != rtc.TrackKind.KIND_AUDIO or publication.sid in self.track_tasks:
            return
        speaker = 'customer' if participant.identity == self.customer.identity else 'operator'
        if speaker == 'operator' and participant.identity != self.operator_identity:
            return
        self.track_tasks[publication.sid] = self.spawn(self.transcribe(track, publication.sid, speaker))

    async def transcribe(self, track, track_id, speaker):
        from livekit import rtc
        from livekit.agents import stt
        from livekit.plugins import azure
        for attempt in range(4):
            model = azure.STT(language='vi-VN', segmentation_silence_timeout_ms=settings.VOICE_STT_SILENCE_MS)
            audio = rtc.AudioStream(track, sample_rate=16000, num_channels=1)
            stream = model.stream()
            item = uuid.uuid4().hex
            started = time.time()
            async def feed():
                async for event in audio:
                    stream.push_frame(event.frame)
                stream.end_input()
            feed_task = asyncio.create_task(feed())
            try:
                async for event in stream:
                    if event.type not in (stt.SpeechEventType.INTERIM_TRANSCRIPT, stt.SpeechEventType.FINAL_TRANSCRIPT) or not event.alternatives:
                        continue
                    final = event.type == stt.SpeechEventType.FINAL_TRANSCRIPT
                    await asyncio.to_thread(self.store.append_transcript, self.call_id,self.ctx.room.name,item,speaker,track_id,event.alternatives[0].text,is_final=final,occurred_at=time.time())
                    if final:
                        item = uuid.uuid4().hex
                await feed_task
                return
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.to_thread(self.store.record_transcript_gap, self.call_id,self.ctx.room.name,track_id,started,'stt_unavailable',ended_at=time.time())
                if attempt < 3:
                    await asyncio.sleep(2**attempt)
            finally:
                feed_task.cancel()
                await asyncio.gather(feed_task,return_exceptions=True)
                await stream.aclose()
                await audio.aclose()
                await model.aclose()

    async def hold(self):
        from livekit import rtc
        path = Path(settings.HOLD_MUSIC_PATH)
        if not path.is_file():
            raise ValueError('Configure a licensed PCM WAV HOLD_MUSIC_PATH')
        with wave.open(str(path),'rb') as sound:
            if sound.getsampwidth()!=2 or sound.getnchannels() not in (1, 2) or sound.getcomptype()!='NONE' or sound.getnframes()==0:
                raise ValueError('Hold music must be nonempty mono or stereo PCM16 WAV')
            rate=sound.getframerate()
            channels=sound.getnchannels()
            source=rtc.AudioSource(rate,channels)
            track=rtc.LocalAudioTrack.create_audio_track('parrotgo-hold',source)
            publication=await self.ctx.room.local_participant.publish_track(track)
            try:
                while True:
                    data=sound.readframes(rate//50)
                    if not data:
                        sound.rewind()
                        continue
                    await source.capture_frame(rtc.AudioFrame(data=data,sample_rate=rate,num_channels=channels,samples_per_channel=len(data)//(2*channels)))
            finally:
                await self.ctx.room.local_participant.unpublish_track(publication.sid)
                await source.aclose()

    async def start_hold(self):
        if not self.hold_task or self.hold_task.done():
            self.hold_task=self.spawn(self.hold())
            def report(task):
                if not task.cancelled() and task.exception():
                    logger.warning('Hold music unavailable')
                    self.spawn(asyncio.to_thread(self.store.record_transcript_gap,self.call_id,self.ctx.room.name,'hold',time.time(),'hold_music_unavailable'))
            self.hold_task.add_done_callback(report)

    async def stop_hold(self):
        if self.hold_task:
            self.hold_task.cancel()
            await asyncio.gather(self.hold_task,return_exceptions=True)
            self.hold_task=None

    async def remove_operator(self, device):
        from livekit import api
        async with api.LiveKitAPI() as client:
            try:
                await client.room.remove_participant(api.RoomParticipantIdentity(room=self.ctx.room.name,identity='operator-'+device))
            except api.TwirpError as exc:
                if exc.code != 'not_found':
                    raise

    async def authorize_operator(self, identity):
        from livekit import api
        async with api.LiveKitAPI() as client:
            await client.room.update_participant(api.UpdateParticipantRequest(
                room=self.ctx.room.name,identity=identity,
                permission=api.ParticipantPermission(can_publish=True,can_subscribe=True,can_publish_data=False)))
        self.authorized_identity=identity

    async def poll(self):
        while True:
            try:
                call=await asyncio.to_thread(self.store.detail, self.call_id)
                if self.store.clock()-self.last_admin_tick>=5:
                    await asyncio.to_thread(self.store.heartbeat, 'worker:'+self.ctx.room.name, 'online')
                    try:
                        await self.reconcile_monitors()
                    except Exception:
                        logger.warning('Monitor permissions unavailable; retrying without changing call ownership')
                    self.last_admin_tick=self.store.clock()
                if not self.detached and not await asyncio.to_thread(self.runner.db.owns_request):
                    await self.end_room()
                    return
                await asyncio.to_thread(self.store.expire)
                from src.services.dashboard_text import dispatch_one_async
                await dispatch_one_async(self.store, self.call_id, self.controller)
                if call['lifecycle']=='bot':
                    state=await asyncio.to_thread(self.runner.voice_snapshot)
                    if state and state != self.last_snapshot:
                        snapshot={'name':self.runner.name,'phone':self.runner.phone,'slots':state.get('booking_slots',{}),
                                  'booking_status':state.get('booking_status','collecting')}
                        await asyncio.to_thread(self.store.update_snapshot, self.call_id,self.runner.session_id,snapshot)
                        self.last_snapshot=state
                    if state.get('booking_status')=='operator_required':
                        # Let the committed transfer announcement finish; no new graph turns are accepted.
                        if not self.controller.busy():
                            await asyncio.to_thread(self.store.request_handoff, self.call_id,state.get('handoff_reason') or 'operator_requested')
                            call=await asyncio.to_thread(self.store.detail, self.call_id)
                if call['lifecycle'] in ('waiting','connecting','operator','reconnecting'):
                    await self.detach_bot()
                if call['lifecycle'] in ('waiting','reconnecting'):
                    await self.start_hold()
                for command in await asyncio.to_thread(self.store.pending_commands, self.call_id):
                    if command['completed_at'] is not None:
                        continue
                    payload=json.loads(command['payload_json'])
                    try:
                        current=await asyncio.to_thread(self.store.detail, self.call_id)
                        if command['kind']=='takeover':
                            # A completed ACK is replay-safe even if command completion was interrupted.
                            token=await asyncio.to_thread(self.store.owner_token, self.call_id,payload['email'],payload['device'])
                            if token != payload['token']:
                                raise DashboardConflict('Ownership superseded')
                            if current['lifecycle']=='connecting':
                                if command['version'] != current['version']:
                                    raise DashboardConflict('Command version superseded')
                                await self.detach_bot()
                                if payload.get('old_device'):
                                    await self.remove_operator(payload['old_device'])
                                self.operator_identity='operator-'+payload['device']
                                self.operator_connected=False
                                await self.start_hold()
                                await asyncio.to_thread(self.store.acknowledge_claim, self.call_id,payload['email'],payload['device'],token)
                        elif command['kind']=='wait':
                            if current['lifecycle']=='waiting':
                                await self.detach_bot()
                                await self.start_hold()
                        elif command['kind']=='end':
                            if current['lifecycle']=='ended':
                                await self.end_room()
                        await asyncio.to_thread(self.store.complete_command, command['command_id'])
                    except DashboardConflict:
                        await asyncio.to_thread(self.store.complete_command, command['command_id'],'ownership_or_deadline_changed')
                call=await asyncio.to_thread(self.store.detail, self.call_id)
                if call['lifecycle']=='operator':
                    identity='operator-'+call['owner_device']
                    self.operator_identity=identity
                    peer=next((p for p in self.ctx.room.remote_participants.values() if p.identity==identity),None)
                    if peer:
                        if self.authorized_identity != identity:
                            await self.authorize_operator(identity)
                        if not self.operator_connected:
                            for publication in peer.track_publications.values():
                                if publication.track:
                                    self.subscribe(publication.track,publication,peer)
                        self.operator_connected=True
                        await self.stop_hold()
                    elif self.operator_connected:
                        token=await asyncio.to_thread(self.store.owner_token, self.call_id,call['owner_email'],call['owner_device'])
                        await asyncio.to_thread(self.store.operator_disconnected, self.call_id,call['owner_email'],call['owner_device'],token)
                    elif self.store.clock()-call['updated_at']>30:
                        token=await asyncio.to_thread(self.store.owner_token, self.call_id,call['owner_email'],call['owner_device'])
                        await asyncio.to_thread(self.store.operator_disconnected, self.call_id,call['owner_email'],call['owner_device'],token)
                elif call['lifecycle']=='reconnecting':
                    identity='operator-'+call['owner_device']
                    if any(p.identity==identity for p in self.ctx.room.remote_participants.values()):
                        token=await asyncio.to_thread(self.store.owner_token, self.call_id,call['owner_email'],call['owner_device'])
                        await asyncio.to_thread(self.store.operator_reconnected, self.call_id,call['owner_email'],call['owner_device'],token)
                        await self.stop_hold()
                if call['lifecycle']=='ended':
                    await self.end_room()
                    return
                if self.redis and self.redis_pending and not await asyncio.to_thread(self.store.pending_commands, self.call_id):
                    pending = list(self.redis_pending)
                    await self.redis.xack('parrotgo:dashboard',self.redis_group,*pending)
                    self.redis_pending = [item for item in self.redis_pending if item not in pending]
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning('Dashboard voice reconciliation failed; retrying without ACK')
            try:
                await asyncio.wait_for(self.wakeup.wait(),timeout=.5)
            except asyncio.TimeoutError:
                pass
            self.wakeup.clear()

    async def end_room(self):
        from livekit import api
        self.stopping=True
        await self.detach_bot()
        await self.stop_hold()
        async with api.LiveKitAPI() as client:
            await client.room.delete_room(api.DeleteRoomRequest(room=self.ctx.room.name))
        self.ctx.shutdown(reason='dashboard call ended')

    async def start(self, callback=False):
        self.ctx.room.on('track_subscribed',self.subscribe)
        def disconnected(participant):
            self.monitor_permissions.discard(participant.identity)
            if participant.identity == self.authorized_identity:
                self.authorized_identity = None
            if participant.identity==self.customer.identity and not self.stopping:
                self.spawn(asyncio.to_thread(self.store.end_customer,self.call_id))
        self.ctx.room.on('participant_disconnected',disconnected)
        def connected(participant):
            if participant.identity.startswith('monitor-'):
                self.spawn(self.reconcile_monitors())
            if participant.identity.startswith('operator-'):
                async def verify_operator():
                    call=await asyncio.to_thread(self.store.detail,self.call_id)
                    if participant.identity != 'operator-'+str(call['owner_device']):
                        await self.remove_operator(participant.identity.removeprefix('operator-'))
                self.spawn(verify_operator())
        self.ctx.room.on('participant_connected',connected)
        if callback:
            call=await asyncio.to_thread(self.store.detail, self.call_id)
            self.operator_identity='operator-'+call['owner_device']
            await self.detach_bot()
            token=await asyncio.to_thread(self.store.owner_token, self.call_id,call['owner_email'],call['owner_device'])
            await asyncio.to_thread(self.store.acknowledge_claim, self.call_id,call['owner_email'],call['owner_device'],token)
            await self.start_hold()
        self.spawn(self.poll())
        self.spawn(self.consume())

    async def close(self):
        self.stopping=True
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        if self.redis:
            await self.redis.aclose()
        try:
            # A stopped job cannot leave an apparently live room indefinitely.
            await asyncio.to_thread(self.store.end_customer, self.call_id)
        except Exception:
            logger.warning('Unable to persist dashboard worker shutdown')
