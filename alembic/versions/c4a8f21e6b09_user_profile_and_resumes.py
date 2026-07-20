"""user profile and resumes

Revision ID: c4a8f21e6b09
Revises: b1cd2d86b346
Create Date: 2026-07-20 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa


revision = 'c4a8f21e6b09'
down_revision = 'b1cd2d86b346'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'user_profiles',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('phone', sa.String(length=64), nullable=False),
        sa.Column('current_city', sa.String(length=128), nullable=False),
        sa.Column('preferred_cities', sa.JSON(), nullable=False),
        sa.Column('experience_years', sa.Float(), nullable=False),
        sa.Column('current_ctc', sa.String(length=64), nullable=False),
        sa.Column('expected_ctc', sa.String(length=64), nullable=False),
        sa.Column('notice_period', sa.String(length=64), nullable=False),
        sa.Column('skills', sa.JSON(), nullable=False),
        sa.Column('skill_experience', sa.JSON(), nullable=False),
        sa.Column('default_skill_experience_years', sa.Float(), nullable=False),
        sa.Column('education', sa.Text(), nullable=False),
        sa.Column('portfolio_url', sa.String(length=512), nullable=False),
        sa.Column('linkedin_url', sa.String(length=512), nullable=False),
        sa.Column('github_url', sa.String(length=512), nullable=False),
        sa.Column('resume_headline', sa.Text(), nullable=False),
        sa.Column('cover_letter_template', sa.Text(), nullable=False),
        sa.Column('work_authorization', sa.String(length=128), nullable=False),
        sa.Column('current_company', sa.String(length=255), nullable=False),
        sa.Column('current_role', sa.String(length=255), nullable=False),
        sa.Column('relevant_experience', sa.String(length=64), nullable=False),
        sa.Column('last_working_day', sa.String(length=64), nullable=False),
        sa.Column('earliest_joining_date', sa.String(length=64), nullable=False),
        sa.Column('currently_serving_notice', sa.String(length=8), nullable=False),
        sa.Column('can_buyout_notice', sa.String(length=8), nullable=False),
        sa.Column('pref_relocate', sa.String(length=8), nullable=False),
        sa.Column('pref_anywhere_india', sa.String(length=8), nullable=False),
        sa.Column('pref_international', sa.String(length=8), nullable=False),
        sa.Column('pref_travel', sa.String(length=8), nullable=False),
        sa.Column('pref_wfo', sa.String(length=8), nullable=False),
        sa.Column('pref_hybrid', sa.String(length=8), nullable=False),
        sa.Column('pref_remote', sa.String(length=8), nullable=False),
        sa.Column('pref_rotational_shifts', sa.String(length=8), nullable=False),
        sa.Column('pref_night_shifts', sa.String(length=8), nullable=False),
        sa.Column('pref_weekends', sa.String(length=8), nullable=False),
        sa.Column('pref_overtime', sa.String(length=8), nullable=False),
        sa.Column('pref_f2f_interviews', sa.String(length=8), nullable=False),
        sa.Column('age', sa.Integer(), nullable=True),
        sa.Column('gender', sa.String(length=32), nullable=False),
        sa.Column('has_disability', sa.Boolean(), nullable=False),
        sa.Column('disability_details', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_profile_user'),
    )
    op.create_index(op.f('ix_user_profiles_user_id'), 'user_profiles', ['user_id'], unique=False)

    op.create_table(
        'user_resumes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('label', sa.String(length=255), nullable=False),
        sa.Column('original_filename', sa.String(length=255), nullable=False),
        sa.Column('stored_filename', sa.String(length=255), nullable=False),
        sa.Column('content_type', sa.String(length=128), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('keywords', sa.JSON(), nullable=False),
        sa.Column('is_default', sa.Boolean(), nullable=False),
        sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_user_resumes_user_id'), 'user_resumes', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_user_resumes_user_id'), table_name='user_resumes')
    op.drop_table('user_resumes')
    op.drop_index(op.f('ix_user_profiles_user_id'), table_name='user_profiles')
    op.drop_table('user_profiles')
