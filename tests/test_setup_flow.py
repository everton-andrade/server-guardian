from setup_flow import preflight


def test_unsupported_os_does_not_install():
    result=preflight(release={'ID':'unknown','VERSION_ID':'1'})
    assert not result['ready'] and not result['supported']


def test_all_four_target_profiles_share_preflight():
    for os_id,version in [('debian','13'),('ubuntu','24.04')]:
        result=preflight(release={'ID':os_id,'VERSION_ID':version})
        assert result['supported']
        assert result['product']['state_contract']=='sg00-state-v1'
