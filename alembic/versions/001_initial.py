"""initial migration with task_metadata

Revision ID: 001_initial
Revises: 
Create Date: 2025-07-27 20:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '001_initial'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create TaskStatus enum
    task_status_enum = postgresql.ENUM(
        'pending', 'processing', 'completed', 'failed', 'cancelled',
        name='taskstatus'
    )
    task_status_enum.create(op.get_bind())

    # Create IssueType enum  
    issue_type_enum = postgresql.ENUM(
        'bug', 'style', 'performance', 'security', 'maintainability', 'documentation',
        name='issuetype'
    )
    issue_type_enum.create(op.get_bind())

    # Create IssueSeverity enum
    issue_severity_enum = postgresql.ENUM(
        'low', 'medium', 'high', 'critical', 'info',
        name='issueseverity'
    )
    issue_severity_enum.create(op.get_bind())

    # Create analysis_tasks table
    op.create_table('analysis_tasks',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('repo_url', sa.String(), nullable=False),
        sa.Column('pr_number', sa.Integer(), nullable=False),
        sa.Column('status', task_status_enum, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('progress', sa.Integer(), nullable=False, default=0),
        sa.Column('task_metadata', sa.JSON(), nullable=False, default={}),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_analysis_tasks_repo_url'), 'analysis_tasks', ['repo_url'])
    op.create_index(op.f('ix_analysis_tasks_pr_number'), 'analysis_tasks', ['pr_number'])
    op.create_index(op.f('ix_analysis_tasks_status'), 'analysis_tasks', ['status'])

    # Create analysis_results table
    op.create_table('analysis_results',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('task_id', sa.String(), nullable=False),
        sa.Column('file_path', sa.String(), nullable=False),
        sa.Column('language', sa.String(), nullable=True),
        sa.Column('total_lines', sa.Integer(), nullable=True),
        sa.Column('lines_analyzed', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['task_id'], ['analysis_tasks.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_analysis_results_task_id'), 'analysis_results', ['task_id'])
    op.create_index(op.f('ix_analysis_results_file_path'), 'analysis_results', ['file_path'])
    op.create_index(op.f('ix_analysis_results_language'), 'analysis_results', ['language'])

    # Create code_issues table
    op.create_table('code_issues',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('result_id', sa.String(), nullable=False),
        sa.Column('issue_type', issue_type_enum, nullable=False),
        sa.Column('severity', issue_severity_enum, nullable=False),
        sa.Column('line_number', sa.Integer(), nullable=True),
        sa.Column('column_number', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('suggestion', sa.Text(), nullable=True),
        sa.Column('code_snippet', sa.Text(), nullable=True),
        sa.Column('confidence_score', sa.Integer(), nullable=False, default=100),
        sa.Column('rule_id', sa.String(), nullable=True),
        sa.ForeignKeyConstraint(['result_id'], ['analysis_results.id'], ),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_code_issues_result_id'), 'code_issues', ['result_id'])
    op.create_index(op.f('ix_code_issues_issue_type'), 'code_issues', ['issue_type'])
    op.create_index(op.f('ix_code_issues_severity'), 'code_issues', ['severity'])
    op.create_index(op.f('ix_code_issues_line_number'), 'code_issues', ['line_number'])
    op.create_index(op.f('ix_code_issues_rule_id'), 'code_issues', ['rule_id'])


def downgrade() -> None:
    op.drop_table('code_issues')
    op.drop_table('analysis_results')
    op.drop_table('analysis_tasks')
    
    # Drop enums
    op.execute('DROP TYPE IF EXISTS issueseverity')
    op.execute('DROP TYPE IF EXISTS issuetype') 
    op.execute('DROP TYPE IF EXISTS taskstatus')
