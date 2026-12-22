"""将三级预警调整为最高严重等级。

Revision ID: 20261210_0041
Revises: 20261124_0040
Create Date: 2026-12-10
"""

from alembic import op

revision = "20261210_0041"
down_revision = "20261124_0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """交换一级和三级数据，保留已有记录原本表达的严重程度。"""
    op.execute(
        """
        UPDATE public.t_alert_record
        SET alert_level = CASE alert_level
            WHEN 1 THEN 3
            WHEN 3 THEN 1
            ELSE alert_level
        END
        WHERE alert_level IN (1, 3)
        """
    )
    op.execute(
        """
        UPDATE public.t_alert_threshold
        SET level1_upper = level3_upper,
            level1_lower = level3_lower,
            level3_upper = level1_upper,
            level3_lower = level1_lower
        """
    )
    op.execute(
        """
        ALTER TABLE public.t_alert_record
        ALTER COLUMN alert_level SET DEFAULT 3
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_record.alert_level IS
          '告警等级：1一级黄色一般，2二级橙色重要，3三级红色最严重'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level1_upper IS
          '一级告警上限，监测值大于该值时触发一级黄色预警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level1_lower IS
          '一级告警下限，监测值小于该值时触发一级黄色预警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level2_upper IS
          '二级告警上限，监测值大于该值时触发二级橙色预警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level2_lower IS
          '二级告警下限，监测值小于该值时触发二级橙色预警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level3_upper IS
          '三级告警上限，监测值大于该值时触发三级红色预警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level3_lower IS
          '三级告警下限，监测值小于该值时触发三级红色预警'
        """
    )


def downgrade() -> None:
    """恢复一级为最高严重等级的旧语义。"""
    op.execute(
        """
        UPDATE public.t_alert_record
        SET alert_level = CASE alert_level
            WHEN 1 THEN 3
            WHEN 3 THEN 1
            ELSE alert_level
        END
        WHERE alert_level IN (1, 3)
        """
    )
    op.execute(
        """
        UPDATE public.t_alert_threshold
        SET level1_upper = level3_upper,
            level1_lower = level3_lower,
            level3_upper = level1_upper,
            level3_lower = level1_lower
        """
    )
    op.execute(
        """
        ALTER TABLE public.t_alert_record
        ALTER COLUMN alert_level SET DEFAULT 1
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_record.alert_level IS
          '告警等级：阈值超限支持1/2/3级；其余告警类型固定为1级，默认1'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level1_upper IS
          '一级告警上限，监测值大于该值时触发一级红色告警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level1_lower IS
          '一级告警下限，监测值小于该值时触发一级红色告警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level2_upper IS
          '二级告警上限，监测值大于该值时触发二级橙色告警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level2_lower IS
          '二级告警下限，监测值小于该值时触发二级橙色告警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level3_upper IS
          '三级告警上限，监测值大于该值时触发三级黄色告警'
        """
    )
    op.execute(
        """
        COMMENT ON COLUMN public.t_alert_threshold.level3_lower IS
          '三级告警下限，监测值小于该值时触发三级黄色告警'
        """
    )
