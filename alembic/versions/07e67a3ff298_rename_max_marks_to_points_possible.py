"""rename_max_marks_to_points_possible

Revision ID: 07e67a3ff298
Revises: 716012a2db45
Create Date: 2025-02-22 18:34:14.852607

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '07e67a3ff298'
down_revision: Union[str, None] = '716012a2db45'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
