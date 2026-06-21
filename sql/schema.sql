-- ============================================================
-- 非营利组织志愿者工时认证与技能匹配平台 数据库建表脚本
-- 数据库: PostgreSQL 14+
-- 作者: NGO Volunteer Platform
-- ============================================================

-- 创建UUID扩展
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ============================================================
-- 1. 用户表 (users) - 存储志愿者和管理员账号信息
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 用户唯一标识
    username        VARCHAR(50) UNIQUE NOT NULL,                 -- 登录用户名
    email           VARCHAR(100) UNIQUE NOT NULL,                -- 邮箱地址
    phone           VARCHAR(20),                                  -- 手机号
    password_hash   VARCHAR(255) NOT NULL,                        -- 密码哈希(BCrypt)
    full_name       VARCHAR(100) NOT NULL,                        -- 真实姓名
    gender          VARCHAR(10),                                  -- 性别: male/female/other
    birth_date      DATE,                                         -- 出生日期
    avatar_url      VARCHAR(500),                                 -- 头像URL
    role            VARCHAR(20) NOT NULL DEFAULT 'volunteer',     -- 角色: volunteer/admin
    status          VARCHAR(20) NOT NULL DEFAULT 'active',        -- 账号状态: active/inactive/banned
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

-- 用户表索引
CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);
CREATE INDEX IF NOT EXISTS idx_users_status ON users(status);
CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- ============================================================
-- 2. 技能标签表 (skills) - 系统预置的专业技能分类
-- ============================================================
CREATE TABLE IF NOT EXISTS skills (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 技能唯一标识
    name            VARCHAR(100) UNIQUE NOT NULL,                 -- 技能名称: 如 医疗急救、心理咨询、平面设计
    category        VARCHAR(50),                                  -- 技能分类: 如 医疗、教育、设计、法律
    description     TEXT,                                         -- 技能描述
    icon            VARCHAR(255),                                 -- 技能图标
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,                -- 是否启用
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

-- 技能表索引
CREATE INDEX IF NOT EXISTS idx_skills_category ON skills(category);
CREATE INDEX IF NOT EXISTS idx_skills_is_active ON skills(is_active);

-- 预置常用技能数据
INSERT INTO skills (name, category, description) VALUES
('医疗急救', '医疗健康', '具备心肺复苏、止血包扎等急救技能及相关证书'),
('心理咨询', '医疗健康', '持有心理咨询师资质，可提供心理疏导服务'),
('平面设计', '创意设计', '精通Photoshop/Illustrator等设计软件'),
('视频剪辑', '创意设计', '熟练使用Premiere/剪映等视频编辑工具'),
('法律支援', '法律咨询', '持有律师执业证或法律相关从业资格'),
('外语翻译', '语言服务', '精通英语/日语/韩语等一门或多门外语'),
('教育辅导', '教育培训', '具备教师资格或家教经验'),
('活动策划', '组织管理', '具有大型活动组织策划经验'),
('摄影摄像', '创意设计', '专业摄影摄像设备操作及后期处理'),
('驾驶支援', '交通出行', '持有C1及以上驾照，驾驶经验丰富')
ON CONFLICT (name) DO NOTHING;

-- ============================================================
-- 3. 志愿者档案扩展表 (volunteer_profiles) - 志愿者多维画像
-- ============================================================
CREATE TABLE IF NOT EXISTS volunteer_profiles (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 档案ID
    user_id         UUID UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- 关联用户ID
    id_card_no      VARCHAR(20),                                  -- 身份证号(加密存储)
    address         VARCHAR(500),                                 -- 居住地址
    emergency_contact VARCHAR(100),                               -- 紧急联系人
    emergency_phone  VARCHAR(20),                                 -- 紧急联系电话
    bio             TEXT,                                         -- 个人简介
    service_preferences TEXT,                                     -- 服务偏好(可存JSON数组)
    available_times TEXT,                                         -- 可服务时间段(JSON格式)
    total_hours     DECIMAL(10,2) NOT NULL DEFAULT 0,             -- 累计服务时长(小时)
    rating          DECIMAL(3,2) NOT NULL DEFAULT 5.00,           -- 综合评分(0-5)
    is_verified     BOOLEAN NOT NULL DEFAULT FALSE,               -- 是否已实名认证
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

-- ============================================================
-- 4. 志愿者-技能关联表 (volunteer_skills) - 多对多关联
-- ============================================================
CREATE TABLE IF NOT EXISTS volunteer_skills (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 关联ID
    volunteer_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- 志愿者ID
    skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE, -- 技能ID
    proficiency     VARCHAR(20) NOT NULL DEFAULT 'intermediate',  -- 熟练度: beginner/intermediate/advanced/expert
    cert_number     VARCHAR(100),                                 -- 相关证书编号
    years_of_exp    INTEGER DEFAULT 0,                            -- 相关经验年限
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 更新时间
    UNIQUE (volunteer_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_volunteer_skills_volunteer ON volunteer_skills(volunteer_id);
CREATE INDEX IF NOT EXISTS idx_volunteer_skills_skill ON volunteer_skills(skill_id);

-- ============================================================
-- 5. 资质证明图片表 (certificates) - 志愿者上传的资质证书
-- ============================================================
CREATE TABLE IF NOT EXISTS user_certificates (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 证书ID
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- 所属用户ID
    skill_id        UUID REFERENCES skills(id) ON DELETE SET NULL,         -- 关联技能ID(可选)
    cert_name       VARCHAR(200) NOT NULL,                        -- 证书名称
    cert_type       VARCHAR(50),                                  -- 证书类型: qualification/award/other
    issuer          VARCHAR(200),                                 -- 颁发机构
    issue_date      DATE,                                         -- 颁发日期
    expiry_date     DATE,                                         -- 有效期至
    image_url       VARCHAR(500) NOT NULL,                        -- 证书图片URL
    verify_status   VARCHAR(20) NOT NULL DEFAULT 'pending',       -- 审核状态: pending/approved/rejected
    verify_remark   VARCHAR(500),                                 -- 审核备注
    verified_by     UUID REFERENCES users(id) ON DELETE SET NULL, -- 审核人ID
    verified_at     TIMESTAMPTZ,                                  -- 审核时间
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 上传时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

CREATE INDEX IF NOT EXISTS idx_user_certificates_user ON user_certificates(user_id);
CREATE INDEX IF NOT EXISTS idx_user_certificates_status ON user_certificates(verify_status);

-- ============================================================
-- 6. 服务项目表 (projects) - 管理员发布的志愿服务活动
-- ============================================================
CREATE TABLE IF NOT EXISTS projects (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 项目ID
    title           VARCHAR(200) NOT NULL,                        -- 项目标题
    description     TEXT NOT NULL,                                -- 项目详细描述
    cover_image     VARCHAR(500),                                 -- 项目封面图
    category        VARCHAR(50),                                  -- 项目分类: 社区服务/环保/教育/医疗等
    location        VARCHAR(500),                                 -- 服务地点
    start_date      DATE NOT NULL,                                -- 活动开始日期
    end_date        DATE NOT NULL,                                -- 活动结束日期
    start_time      TIME NOT NULL,                                -- 每日服务开始时间
    end_time        TIME NOT NULL,                                -- 每日服务结束时间
    max_volunteers  INTEGER NOT NULL DEFAULT 10,                  -- 最大招募人数
    current_volunteers INTEGER NOT NULL DEFAULT 0,                -- 当前报名人数
    requirements    TEXT,                                         -- 志愿者要求说明
    contact_name    VARCHAR(100),                                 -- 项目联系人
    contact_phone   VARCHAR(20),                                  -- 联系电话
    status          VARCHAR(20) NOT NULL DEFAULT 'draft',         -- 项目状态: draft/recruiting/ongoing/completed/cancelled
    created_by      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- 发布人(管理员)ID
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

CREATE INDEX IF NOT EXISTS idx_projects_status ON projects(status);
CREATE INDEX IF NOT EXISTS idx_projects_category ON projects(category);
CREATE INDEX IF NOT EXISTS idx_projects_date ON projects(start_date, end_date);
CREATE INDEX IF NOT EXISTS idx_projects_created_by ON projects(created_by);

-- ============================================================
-- 7. 项目-技能需求关联表 (project_skill_requirements)
-- ============================================================
CREATE TABLE IF NOT EXISTS project_skill_requirements (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- ID
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE, -- 项目ID
    skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,   -- 所需技能ID
    min_level       VARCHAR(20) NOT NULL DEFAULT 'beginner',      -- 最低技能要求
    required_count  INTEGER NOT NULL DEFAULT 1,                   -- 该技能需要的人数
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 更新时间
    UNIQUE (project_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_project_skill_req_project ON project_skill_requirements(project_id);
CREATE INDEX IF NOT EXISTS idx_project_skill_req_skill ON project_skill_requirements(skill_id);

-- ============================================================
-- 8. 志愿者报名表 (registrations) - 志愿者报名申请
-- ============================================================
CREATE TABLE IF NOT EXISTS registrations (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 报名ID
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,   -- 项目ID
    volunteer_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,      -- 志愿者ID
    apply_remark    VARCHAR(500),                                 -- 志愿者申请留言
    register_status VARCHAR(20) NOT NULL DEFAULT 'pending',       -- 报名状态: pending/approved/rejected/cancelled
    review_remark   VARCHAR(500),                                 -- 管理员审核备注
    reviewed_by     UUID REFERENCES users(id) ON DELETE SET NULL, -- 审核人ID
    reviewed_at     TIMESTAMPTZ,                                  -- 审核时间
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 申请时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 更新时间
    UNIQUE (project_id, volunteer_id)
);

CREATE INDEX IF NOT EXISTS idx_registrations_project ON registrations(project_id);
CREATE INDEX IF NOT EXISTS idx_registrations_volunteer ON registrations(volunteer_id);
CREATE INDEX IF NOT EXISTS idx_registrations_status ON registrations(register_status);

-- ============================================================
-- 9. 工时记录表 (work_hours) - 核心：工时记录与审核
-- ============================================================
-- 【重点字段说明】
--   verify_status: 工时审核状态，是整个工时认证系统的核心字段
--     - pending    : 待审核 - 志愿者签到后初始状态
--     - reviewing  : 审核中 - 管理员已查看，正在核实
--     - approved   : 已通过 - 审核通过，计入有效工时
--     - rejected   : 已驳回 - 审核未通过，不计入工时
--     - adjusted   : 已调整 - 管理员已调整实际工时后通过
-- ============================================================
CREATE TABLE IF NOT EXISTS work_hours (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 工时记录ID
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,   -- 关联项目ID
    volunteer_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,      -- 关联志愿者ID
    registration_id UUID NOT NULL REFERENCES registrations(id) ON DELETE CASCADE, -- 关联报名ID
    service_date    DATE NOT NULL,                                -- 服务日期
    clock_in_time   TIMESTAMPTZ,                                  -- 签到时间
    clock_out_time  TIMESTAMPTZ,                                  -- 签退时间
    declared_hours  DECIMAL(5,2) NOT NULL,                        -- 志愿者申报工时(小时)
    actual_hours    DECIMAL(5,2),                                 -- 管理员核定实际工时(小时)
    -- ========== 重点字段：工时审核状态 ==========
    verify_status   VARCHAR(20) NOT NULL DEFAULT 'pending',       -- 审核状态: pending/reviewing/approved/rejected/adjusted
    -- ===============================================
    verify_remark   VARCHAR(500),                                 -- 审核备注(驳回原因、调整说明等)
    work_content    TEXT,                                         -- 当日服务工作内容
    verified_by     UUID REFERENCES users(id) ON DELETE SET NULL, -- 审核人ID
    verified_at     TIMESTAMPTZ,                                  -- 审核时间
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

-- 工时记录表索引
CREATE INDEX IF NOT EXISTS idx_work_hours_volunteer ON work_hours(volunteer_id);
CREATE INDEX IF NOT EXISTS idx_work_hours_project ON work_hours(project_id);
CREATE INDEX IF NOT EXISTS idx_work_hours_date ON work_hours(service_date);
-- 【重点索引】工时审核状态索引 - 用于快速筛选待审核记录
CREATE INDEX IF NOT EXISTS idx_work_hours_verify_status ON work_hours(verify_status);

-- ============================================================
-- 10. 电子志愿服务证书表 (service_certificates)
-- ============================================================
CREATE TABLE IF NOT EXISTS service_certificates (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 证书ID
    certificate_no  VARCHAR(50) UNIQUE NOT NULL,                  -- 证书编号(唯一)
    volunteer_id    UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,      -- 志愿者ID
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,   -- 项目ID
    total_hours     DECIMAL(10,2) NOT NULL,                       -- 本次证书累计有效工时
    issued_date     DATE NOT NULL,                                -- 颁发日期
    qr_code_url     VARCHAR(500),                                 -- 二维码图片URL
    certificate_url VARCHAR(500) NOT NULL,                        -- 证书PDF/图片URL
    verify_token    VARCHAR(100) UNIQUE NOT NULL,                 -- 防伪校验Token(二维码内含)
    is_issued       BOOLEAN NOT NULL DEFAULT TRUE,                -- 是否已颁发
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

CREATE INDEX IF NOT EXISTS idx_service_certs_volunteer ON service_certificates(volunteer_id);
CREATE INDEX IF NOT EXISTS idx_service_certs_project ON service_certificates(project_id);
CREATE INDEX IF NOT EXISTS idx_service_certs_verify ON service_certificates(verify_token);

-- ============================================================
-- 11. 消息通知表 (notifications) - 智能匹配推送、审核通知等
-- ============================================================
CREATE TABLE IF NOT EXISTS notifications (
    id              UUID PRIMARY KEY DEFAULT uuid_generate_v4(),  -- 通知ID
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- 接收用户ID
    type            VARCHAR(50) NOT NULL,                         -- 通知类型: project_match/registration_approved/registration_rejected/hours_approved/hours_rejected/certificate_issued/system
    title           VARCHAR(200) NOT NULL,                        -- 通知标题
    content         TEXT,                                         -- 通知内容
    related_id      UUID,                                         -- 关联业务ID(项目ID/报名ID/工时ID/证书ID)
    is_read         BOOLEAN NOT NULL DEFAULT FALSE,               -- 是否已读
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),           -- 创建时间
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()            -- 更新时间
);

CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_notifications_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_notifications_type ON notifications(type);

-- ============================================================
-- 自动更新时间戳触发器函数
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 为需要自动更新时间的表绑定触发器
DROP TRIGGER IF EXISTS update_users_updated_at ON users;
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_volunteer_profiles_updated_at ON volunteer_profiles;
CREATE TRIGGER update_volunteer_profiles_updated_at BEFORE UPDATE ON volunteer_profiles
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_projects_updated_at ON projects;
CREATE TRIGGER update_projects_updated_at BEFORE UPDATE ON projects
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_work_hours_updated_at ON work_hours;
CREATE TRIGGER update_work_hours_updated_at BEFORE UPDATE ON work_hours
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_skills_updated_at ON skills;
CREATE TRIGGER update_skills_updated_at BEFORE UPDATE ON skills
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_volunteer_skills_updated_at ON volunteer_skills;
CREATE TRIGGER update_volunteer_skills_updated_at BEFORE UPDATE ON volunteer_skills
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_user_certificates_updated_at ON user_certificates;
CREATE TRIGGER update_user_certificates_updated_at BEFORE UPDATE ON user_certificates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_project_skill_requirements_updated_at ON project_skill_requirements;
CREATE TRIGGER update_project_skill_requirements_updated_at BEFORE UPDATE ON project_skill_requirements
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_registrations_updated_at ON registrations;
CREATE TRIGGER update_registrations_updated_at BEFORE UPDATE ON registrations
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_service_certificates_updated_at ON service_certificates;
CREATE TRIGGER update_service_certificates_updated_at BEFORE UPDATE ON service_certificates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

DROP TRIGGER IF EXISTS update_notifications_updated_at ON notifications;
CREATE TRIGGER update_notifications_updated_at BEFORE UPDATE ON notifications
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
