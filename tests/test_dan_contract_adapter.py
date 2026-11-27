import pytest
from src.ai_service import propose, mock_esim_assessment


def setup_model(monkeypatch, result):
    import src.live_provider as mod
    monkeypatch.setattr(mod, 'create_model_call', lambda: lambda ctx: result)


def test_dan_required_fields_and_esim_urgent(monkeypatch):
    setup_model(monkeypatch, mock_esim_assessment({'self_initiated':'yes'}))
    case={'journey':'breach_notice', 'opening_message':'My phone lost signal and a new eSIM activated on another device.', 'signals':{}, 'consent':{}}
    result=propose(case, {'self_initiated':'no'})
    required={'journey','risk_level','urgency','primary_action','secondary_actions',
              'escalation_required','escalation_target','relevant_topics','consent_needed',
              'signals_used','reasoning','uncertainty','confidence','ready_for_final'}
    assert set(result) == required
    assert result['primary_action']=='contact_operator_support'
    assert result['risk_level']=='critical'
    assert result['ready_for_final'] is True
    assert result['consent_needed']==[]
    assert result['confidence']==0.0


def test_dan_asks_one_unanswered_topic(monkeypatch):
    setup_model(monkeypatch, mock_esim_assessment({}))
    case={'journey':'breach_notice','opening_message':'I received unexpected eSIM activation notice.', 'signals':{},'consent':{}}
    result=propose(case, {})
    assert result['ready_for_final'] is False
    assert result['relevant_topics']==['self_initiated']


def test_consent_needed_only_when_relevant_not_pregranted(monkeypatch):
    setup_model(monkeypatch, mock_esim_assessment({'self_initiated':'yes'}))
    case={'journey':'breach_notice','opening_message':'I requested a SIM replacement.',
          'signals':{}, 'consent':{'requires_consent':['subscription.recent_events', 'device.security_findings'], 'pre_granted':[]}}
    result=propose(case, {'self_initiated':'yes'})
    assert result['consent_needed']==['subscription.recent_events']
    case['consent']['pre_granted']=['subscription.recent_events']
    result=propose(case, {'self_initiated':'yes'})
    assert result['consent_needed']==[]


def test_missing_journey_fails_closed(monkeypatch):
    setup_model(monkeypatch, mock_esim_assessment({}))
    with pytest.raises(ValueError,match='Invalid or missing journey'):
        propose({'journey':None, 'opening_message':'Something happened', 'signals':{}, 'consent':{}}, {})
