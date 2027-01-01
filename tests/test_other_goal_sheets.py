"""Goals sheets made for other tools. A goal must reach its own person, or the upload must stop and say why."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / 'backend'))

from processors.goals_table_processor import GoalsTableProcessor

LEADERS = (
    'Owner,Role,Goal,Measure / target,Weight %,Type (Individual/Team),Shared with (names; separated),'
    'Depends on (names; separated),Link (optional e.g. K3;S16)\n'
    'Ana,Sales Director,Grow company sales by 6% by December 2027,6% growth,60,Individual,Ben,,K1\n'
    'Ana,Sales Director,Improve customer satisfaction,85 out of 100,40,Team,,Ben,\n'
    'Ben,Quality Lead,Cut the product return rate from 9% to 6% by June 2027,6% rate,100,Individual,Ana,,\n'
)


def read(tmp_path, text):
    path = tmp_path / 'goals.csv'
    path.write_text(text, encoding='utf-8')
    return GoalsTableProcessor().process(str(path))


def by_person(data):
    return {e['employeeName']: e['goals'] for e in data['employees']}


def test_a_leadership_team_sheet_keeps_every_goal_with_its_owner(tmp_path):
    data = read(tmp_path, LEADERS)
    people = by_person(data)
    assert data['columnMapping']['employee_name'] == 'Owner' and data['columnMapping']['employee_id'] is None
    assert data['columnMapping']['department'] is None  # "Type (Individual/Team)" names no team
    assert {name: len(goals) for name, goals in people.items()} == {'Ana': 2, 'Ben': 1}
    assert people['Ana'][0]['goalText'] == 'Grow company sales by 6% by December 2027'
    assert people['Ben'][0]['cascade'] == {'worksWith': 'Ana'}
    assert [g['cascade']['worksWith'] for g in people['Ana']] == ['Ben', 'Ben']  # shared with, and depends on
    assert [g['weight'] for g in people['Ana']] == ['60', '40']


def test_a_target_kept_beside_the_goal_counts_only_when_the_goal_has_no_number(tmp_path):
    goals = by_person(read(tmp_path, LEADERS))['Ana']
    assert goals[0]['goalText'].endswith('December 2027')
    assert goals[1]['goalText'] == 'Improve customer satisfaction | 85 out of 100'


@pytest.mark.parametrize('heading', ['Owner', 'Name', 'Leader', 'Employee', 'Employee Name', 'Goal owner', 'Team member', 'Staff_Name',
                                     'Subject Full Name', 'Name of employee'])
def test_the_heading_for_the_person(tmp_path, heading):
    data = read(tmp_path, f'Shared with (names),Project Name,{heading},Manager Name,Goal\nBen,Alpha,Ana,Cho,Grow sales by 6%\n')
    assert list(by_person(data)) == ['Ana'] and data['columnMapping']['employee_name'] == heading


@pytest.mark.parametrize('headings', ['First Name,Last Name', 'Person A,Person B'])
def test_two_possible_name_columns_stop_the_upload(tmp_path, headings):
    with pytest.raises(ValueError, match='not clear which column.*' + ' or '.join(f'"{h}"' for h in headings.split(','))):
        read(tmp_path, f'{headings},Goal\nAna,Lim,Grow sales by 6%\n')


def test_no_name_column_stops_the_upload(tmp_path):
    with pytest.raises(ValueError, match='not clear whose goals these are.*Project Name, Goal'):
        read(tmp_path, 'Project Name,Goal\nAlpha,Grow sales by 6%\n')


def test_an_id_is_a_word_and_not_part_of_individual(tmp_path):
    data = read(tmp_path, 'Individual or team,UserID,Name,Goal\nIndividual,007,Ana,Grow sales by 6%\n')
    assert data['columnMapping']['employee_id'] == 'UserID' and data['employees'][0]['employeeId'] == '007'


def test_ids_alone_are_enough(tmp_path):
    assert list(by_person(read(tmp_path, 'Employee ID,Goal\nE001,Grow sales by 6%\n'))) == ['E001']


def test_a_measure_column_alone_still_holds_the_goals(tmp_path):
    goals = by_person(read(tmp_path, 'Name,Measure\nAna,Grow sales by 6%\n'))['Ana']
    assert goals[0]['goalText'] == 'Grow sales by 6%'
