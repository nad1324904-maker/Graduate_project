"""Single-board sequencing independent of camera/GPIO implementations."""
from dataclasses import dataclass, field
import time


@dataclass
class StageResult:
    state: str  # pass, fail, unknown
    errors: list = field(default_factory=list)
    details: dict = field(default_factory=dict)


def inspect_assembly(image, inspector):
    """Shared gated analysis; no camera or motor control and no intermediate publish."""
    result = dict(status='UNKNOWN', stages={}, errors=[])
    stage = 'presence'
    try:
        presence = inspector.presence(image)
        result['stages']['presence'] = vars(presence)
        if presence.state not in ('pass','fail','unknown'):
            raise ValueError('Invalid presence state')
        if presence.state == 'fail':
            result['status']='FAIL'
            result['errors'].extend(presence.errors or ['MISSING_COMPONENT'])
        elif presence.state == 'unknown':
            result['errors'].extend(presence.errors or ['PRESENCE_UNCERTAIN'])
        else:
            stage='orientation'
            orientation=inspector.orientation(image)
            result['stages']['orientation']=vars(orientation)
            if orientation.state not in ('pass','fail','unknown'):
                raise ValueError('Invalid orientation state')
            result['status']={'pass':'PASS','fail':'FAIL','unknown':'UNKNOWN'}[orientation.state]
            result['errors'].extend(orientation.errors)
    except Exception as exc:
        result['status']='UNKNOWN'
        result['errors'].append('ERROR_'+stage.upper())
        result['exception']=str(exc)
    if 'orientation' not in result['stages']:
        result['stages']['orientation']=dict(state='skipped',reason='presence_not_confirmed')
    return result


def run_cycle(conveyor, sensor, capture, inspector, output, settle_seconds=3,
              sensor_timeout=60, sleep=time.sleep):
    """Run one cycle, always stop and publish exactly one final result.

    Drivers expose start/stop, wait_for_board(timeout), and capture(output).
    Sensor release/restart and electrical testing are deliberately outside this cycle.
    """
    if not 0 <= settle_seconds <= 60 or sensor_timeout <= 0:
        raise ValueError('Invalid settling/sensor timeout')
    result = dict(status='UNKNOWN', scope='assembly_presence_and_orientation',
                  electrical_test='not_performed', stages={}, errors=[], events=[],
                  settling_method='fixed_delay', conveyor_after_cycle='stopped')
    stage = 'start'

    def event(name):
        result['events'].append(name)

    try:
        stage = 'sensor'
        conveyor.start()
        event('conveyor_started')
        if not sensor.wait_for_board(sensor_timeout):
            result['errors'].append('SENSOR_TIMEOUT')
        else:
            event('board_detected')
            conveyor.stop()
            event('conveyor_stopped')
            stage = 'settling'
            sleep(settle_seconds)
            event('settling_delay_finished')
            stage = 'capture'
            image = capture(output)
            event('image_captured')
            stage = 'presence'
            result.update(inspect_assembly(image,inspector))
    except Exception as exc:
        result['status'] = 'UNKNOWN'
        result['errors'].append('ERROR_'+stage.upper())
        result['exception'] = str(exc)
    finally:
        try:
            conveyor.stop()
            event('hold_stopped')
        except Exception as exc:
            result['status'] = 'UNKNOWN'
            result['conveyor_after_cycle'] = 'stop_not_confirmed'
            result['errors'].append('CONVEYOR_STOP_ERROR')
            result['stop_exception'] = str(exc)
    if 'orientation' not in result['stages']:
        result['stages']['orientation'] = dict(state='skipped', reason='presence_not_confirmed')
    return result
