def queue_button_event_if_idle(button_event, voice_session_lock, tts_is_active):
    if tts_is_active():
        return False
    if not voice_session_lock.acquire(blocking=False):
        return False
    try:
        if tts_is_active():
            return False
        button_event.set()
        return True
    finally:
        voice_session_lock.release()
