"""生成演示数据:开发者 / 技能 / 项目 / 标签 / 投票。

幂等:全程 get_or_create / update_or_create,不删除任何东西,重复运行不会产生重复数据。
随机分配用固定种子(RNG_SEED),所以每次运行的"随机"结果完全一致。
已存在的 superuser 不会被读取、修改或删除。
"""

import random

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projects.models import Project, Review, Tag
from users.models import Profile, Skill

PASSWORD = 'testpass123'
RNG_SEED = 42

# ---------------------------------------------------------------------------
# 开发者:前 5 个是主力用户(会分到项目),后 3 个只参与投票凑票数
# skills 里 (名字, 描述) 的描述为 None 表示这条技能不进"主要技能"区
# ---------------------------------------------------------------------------
PRIMARY_USERNAMES = ['alice', 'bob', 'carlos', 'diana', 'emma']

DEVELOPERS = [
    {
        'username': 'alice',
        'email': 'alice.chen@example.com',
        'name': 'Alice Chen',
        'location': 'Boston, MA',
        'short_intro': 'Backend developer who likes boring, well-indexed databases',
        'bio': (
            "I build Django services that other teams depend on, which mostly means I care a lot "
            "about migrations that don't lock tables and queries that don't fall apart at 10x the "
            "row count. Spent the last two years on a reporting pipeline that went from nightly "
            "batch jobs to near-real-time, and learned more about Postgres query plans than I "
            "ever planned to. Happy to pair on anything involving slow endpoints."
        ),
        'social_github': 'https://github.com/alice',
        'social_twitter': 'https://twitter.com/alicebuilds',
        'social_linkedin': 'https://linkedin.com/in/alice-chen-dev',
        'social_youtube': '',
        'social_website': 'https://alicechen.dev',
        'skills': [
            ('Python', "My default language for anything server-side. Comfortable across the "
                       "stdlib, async, and the packaging story when it inevitably comes up."),
            ('Django', "Six years of it, from small side projects to a multi-tenant app with a few "
                       "hundred thousand daily requests. Strong on the ORM and signal lifecycle."),
            ('PostgreSQL', "Where most of my debugging happens. EXPLAIN ANALYZE, partial indexes, "
                           "and knowing when a query should just become a materialized view."),
            ('Celery', None),
            ('Docker', None),
        ],
    },
    {
        'username': 'bob',
        'email': 'bob.mercer@example.com',
        'name': 'Bob Mercer',
        'location': 'Austin, TX',
        'short_intro': 'Full stack dev, currently spending most of my time in CI pipelines',
        'bio': (
            "Started out writing jQuery for a marketing agency and somehow ended up owning "
            "deployment infrastructure. These days I split my time between React features and "
            "making sure the build that ships them takes under four minutes. I have strong "
            "opinions about keeping staging environments genuinely disposable, and I will happily "
            "explain them to anyone who asks."
        ),
        'social_github': 'https://github.com/bob',
        'social_twitter': 'https://twitter.com/bobmercer',
        'social_linkedin': 'https://linkedin.com/in/bob-mercer',
        'social_youtube': 'https://youtube.com/@bobshipsit',
        'social_website': '',
        'skills': [
            ('JavaScript', "Front to back — browser code, Node tooling, and the occasional "
                           "regrettable build script that outlives its usefulness."),
            ('Docker', "I containerize everything, mostly so that 'works on my machine' stops "
                       "being a conversation. Comfortable with multi-stage builds and slim images."),
            ('React', None),
            ('Terraform', None),
            ('CI/CD', None),
        ],
    },
    {
        'username': 'carlos',
        'email': 'carlos.rivera@example.com',
        'name': 'Carlos Rivera',
        'location': 'Mexico City, MX',
        'short_intro': 'Frontend engineer focused on design systems and accessibility',
        'bio': (
            "I work on the layer where design decisions meet real browsers. Most of my job is "
            "turning a Figma file into components that stay consistent after twenty other people "
            "have touched them. I got into accessibility after watching a screen reader user try "
            "to use something I'd built, which was humbling enough to change how I write markup."
        ),
        'social_github': 'https://github.com/carlos',
        'social_twitter': '',
        'social_linkedin': 'https://linkedin.com/in/carlos-rivera-fe',
        'social_youtube': '',
        'social_website': 'https://carlosrivera.design',
        'skills': [
            ('React', "My daily driver. Most interested in component API design — the props you "
                      "expose end up shaping how the whole team writes UI."),
            ('TypeScript', "Adopted it reluctantly, would not go back. Especially valuable for "
                           "shared component libraries where the types are the documentation."),
            ('Accessibility', "Semantic HTML first, ARIA only when there's no alternative. I test "
                              "with VoiceOver and keyboard-only navigation before shipping."),
            ('CSS Architecture', None),
            ('Figma', None),
        ],
    },
    {
        'username': 'diana',
        'email': 'diana.okafor@example.com',
        'name': 'Diana Okafor',
        'location': 'London, UK',
        'short_intro': 'ML engineer — mostly computer vision, mostly cleaning data',
        'bio': (
            "Nine parts data wrangling to one part model training, which is roughly the honest "
            "ratio nobody puts in the job description. I work on vision models for agricultural "
            "and medical imaging, where the datasets are small and the label noise is real. "
            "Increasingly convinced that a careful evaluation harness beats a clever architecture "
            "most of the time."
        ),
        'social_github': 'https://github.com/diana',
        'social_twitter': 'https://twitter.com/dianaokafor',
        'social_linkedin': 'https://linkedin.com/in/diana-okafor',
        'social_youtube': '',
        'social_website': 'https://okafor.ml',
        'skills': [
            ('Machine Learning', "Vision models end to end: dataset curation, training loops, "
                                 "evaluation, and the unglamorous work of shipping them behind "
                                 "an endpoint that stays up."),
            ('PyTorch', "Preferred framework. Comfortable writing custom datasets, training "
                        "loops, and profiling where the GPU time actually goes."),
            ('Data Analysis', "Before any model, a lot of pandas and a lot of plots. Half the "
                              "wins come from noticing the labels are wrong."),
            ('Python', None),
            ('SQL', None),
        ],
    },
    {
        'username': 'emma',
        'email': 'emma.lindqvist@example.com',
        'name': 'Emma Lindqvist',
        'location': 'Stockholm, SE',
        'short_intro': 'Developer tooling — I make command line things that feel good to use',
        'bio': (
            "I like small sharp tools. Most of what I build is the kind of thing you run twenty "
            "times a day without thinking about it, which means the bar for startup time and "
            "error messages is high. Currently rewriting a couple of my Python CLIs in Rust to "
            "see whether the ergonomics justify the compile times — jury's still out."
        ),
        'social_github': 'https://github.com/emma',
        'social_twitter': 'https://twitter.com/emmabuilds',
        'social_linkedin': '',
        'social_youtube': '',
        'social_website': 'https://emma.tools',
        'skills': [
            ('Python', "Where most of my tools start. Click or Typer for the command tree, Rich "
                       "when the output deserves to be readable."),
            ('CLI Design', "Good defaults, useful --help, errors that say what to do next. Most "
                           "CLI frustration is a design problem, not a technical one."),
            ('Rust', None),
            ('Git Internals', None),
        ],
    },
    # --- 下面 3 个只用于投票,不分配项目 ---
    {
        'username': 'frank',
        'email': 'frank.duarte@example.com',
        'name': 'Frank Duarte',
        'location': 'Lisbon, PT',
        'short_intro': 'API developer, occasional iOS work when nobody else volunteers',
        'bio': (
            "I spend most of my time designing and maintaining REST APIs for mobile clients, "
            "which has made me a stickler for versioning and predictable error shapes. Picked up "
            "Swift out of necessity and stayed for the type system."
        ),
        'social_github': 'https://github.com/frank',
        'social_twitter': '',
        'social_linkedin': 'https://linkedin.com/in/frank-duarte',
        'social_youtube': '',
        'social_website': '',
        'skills': [
            ('Django', "Mostly DRF. Serializers, viewsets, and keeping permission logic in one "
                       "place instead of scattered across views."),
            ('REST API', "Consistent resource naming, sane pagination, and error responses a "
                         "mobile client can actually branch on."),
            ('Swift', None),
            ('PostgreSQL', None),
        ],
    },
    {
        'username': 'grace',
        'email': 'grace.kim@example.com',
        'name': 'Grace Kim',
        'location': 'Seoul, KR',
        'short_intro': 'Data analyst turned engineer — charts that answer an actual question',
        'bio': (
            "I came to engineering from an analytics team, so I tend to start from the question "
            "rather than the dataset. Most of my work is turning messy operational data into "
            "dashboards people check on Monday morning without being asked to."
        ),
        'social_github': 'https://github.com/grace',
        'social_twitter': 'https://twitter.com/gracekimdata',
        'social_linkedin': 'https://linkedin.com/in/grace-kim-data',
        'social_youtube': '',
        'social_website': '',
        'skills': [
            ('Data Analysis', "Exploratory work in pandas, then whatever gets the finding across "
                              "— usually one well-chosen chart rather than a dashboard of twelve."),
            ('D3.js', "For the visualisations that off-the-shelf charting libraries can't do. "
                      "Worth the effort maybe one time in five."),
            ('Python', None),
            ('SQL', None),
        ],
    },
    {
        'username': 'omar',
        'email': 'omar.haddad@example.com',
        'name': 'Omar Haddad',
        'location': 'Berlin, DE',
        'short_intro': 'Platform engineer keeping other people’s services boring',
        'bio': (
            "I work on the internal platform — build tooling, deploy pipelines, and the Kubernetes "
            "clusters underneath. The goal is that product teams never have to think about any of "
            "it. When they do, that's my bug."
        ),
        'social_github': 'https://github.com/omar',
        'social_twitter': '',
        'social_linkedin': 'https://linkedin.com/in/omar-haddad',
        'social_youtube': '',
        'social_website': 'https://omarhaddad.sh',
        'skills': [
            ('Docker', "Build caching, image size, and reproducibility. A slow image build is a "
                       "tax every engineer pays several times a day."),
            ('Kubernetes', "Day-two operations more than greenfield setup — upgrades, resource "
                           "limits, and figuring out why a pod is being evicted."),
            ('Go', None),
            ('Linux', None),
        ],
    },
]

# ---------------------------------------------------------------------------
# 标签
# ---------------------------------------------------------------------------
TAG_NAMES = [
    'Python', 'Django', 'React', 'REST API', 'PostgreSQL',
    'Docker', 'JavaScript', 'Data Analysis', 'CLI', 'Machine Learning',
]

# ---------------------------------------------------------------------------
# 图片。路径都相对 MEDIA_ROOT (= static/images/),项目里已有的图直接复用。
# 没有对应截图的项目/用户显式写回默认图,保证重复运行结果一致。
# ---------------------------------------------------------------------------
PROJECT_IMAGES = {
    'Portfolio Website': 'portfolio.PNG',
    'Mumble Social Network': 'mumble.PNG',
    'Code Sniper': 'codesniper.png',
    'Ecommerce Website': 'django-react-course.jpg',
}
DEFAULT_PROJECT_IMAGE = 'default.jpg'

PROFILE_IMAGES = {
    'bob': 'profiles/cody.jpg',
    'frank': 'profiles/dennis.jpg',
}
DEFAULT_PROFILE_IMAGE = 'profiles/user-default.png'

# ---------------------------------------------------------------------------
# 项目:前 4 个是保留的原有项目名。demo/source 里的 {user} 会填成 owner 的用户名
# ---------------------------------------------------------------------------
PROJECTS = [
    {
        'title': 'Portfolio Website',
        'slug': 'portfolio-website',
        'description': (
            "A personal portfolio built with Django and vanilla JavaScript, with a Markdown-backed "
            "blog and a contact form that pipes through to email. Static assets are served by "
            "WhiteNoise so the whole thing deploys as a single container."
        ),
        'demo': 'https://{user}-portfolio.vercel.app',
    },
    {
        'title': 'Mumble Social Network',
        'slug': 'mumble',
        'description': (
            "A microblogging app where developers post short updates and follow each other. Built "
            "on Django and PostgreSQL, with HTMX handling partial page updates so the timeline "
            "refreshes without a full reload or a frontend framework."
        ),
        'demo': 'https://mumble-{user}.fly.dev',
    },
    {
        'title': 'Code Sniper',
        'slug': 'code-sniper',
        'description': (
            "A snippet manager for the code you keep re-googling. Django REST Framework on the "
            "backend with a React frontend, and full-text search over snippets using PostgreSQL "
            "tsvector columns rather than bolting on a separate search service."
        ),
        'demo': 'https://codesniper.vercel.app',
    },
    {
        'title': 'Ecommerce Website',
        'slug': 'ecommerce-store',
        'description': (
            "A storefront with cart, checkout and order history, taking payments through Stripe "
            "Checkout. Django serves the catalogue out of PostgreSQL, and Celery workers handle "
            "order confirmation emails so checkout never blocks on SMTP."
        ),
        'demo': 'https://{user}-store.up.railway.app',
    },
    {
        'title': 'Commit Lens',
        'slug': 'commit-lens',
        'description': (
            "A CLI that reads a repository's git history and reports who owns which files, where "
            "churn is concentrated, and which modules keep changing together. Written in Python "
            "with Click for the command tree and Rich for the terminal tables."
        ),
        'demo': 'https://pypi.org/project/commit-lens/',
    },
    {
        'title': 'Transit Pulse',
        'slug': 'transit-pulse',
        'description': (
            "A dashboard that pulls a public transit feed and charts delay patterns by line, hour "
            "and season. Pandas does the aggregation, Plotly renders the interactive charts, and a "
            "nightly job refreshes the dataset without any manual steps."
        ),
        'demo': 'https://transit-pulse.streamlit.app',
    },
    {
        'title': 'Sprintboard API',
        'slug': 'sprintboard-api',
        'description': (
            "A REST API for sprint planning — boards, tickets, and assignment history — with JWT "
            "auth and per-workspace permissions. Django REST Framework over PostgreSQL, "
            "containerised with Docker Compose and documented via drf-spectacular."
        ),
        'demo': 'https://sprintboard-api.onrender.com/docs',
    },
    {
        'title': 'Tab Curator',
        'slug': 'tab-curator',
        'description': (
            "A Chrome extension that auto-groups open tabs by domain and lets you park an entire "
            "session for later. Built as a Manifest V3 service worker in vanilla JavaScript, with "
            "sessions stored in IndexedDB so nothing ever leaves the browser."
        ),
        'demo': 'https://chromewebstore.google.com/detail/tab-curator',
    },
    {
        'title': 'Leafscan',
        'slug': 'leafscan',
        'description': (
            "An image classifier that identifies common plant diseases from a photo of a leaf. A "
            "ResNet-18 fine-tuned in PyTorch on the PlantVillage dataset, served behind a small "
            "FastAPI endpoint that returns the top three predictions with confidence scores."
        ),
        'demo': 'https://leafscan-demo.hf.space',
    },
    {
        'title': 'Ledgerline',
        'slug': 'ledgerline',
        'description': (
            "A tool that ingests bank CSV exports, normalises the wildly inconsistent column names "
            "every bank invents, and produces a monthly spending breakdown. Pandas handles the "
            "transforms, with rule-based merchant categorisation you can override in a YAML file."
        ),
        'demo': 'https://pypi.org/project/ledgerline/',
    },
    {
        'title': 'Deckdown',
        'slug': 'deckdown',
        'description': (
            "A static site generator that turns a single Markdown file into a self-contained HTML "
            "slide deck. Pure Python with Jinja2 templates — no build step and no frontend "
            "framework, so the output is one file you can email to someone."
        ),
        'demo': 'https://deckdown.github.io/example',
    },
]

# 评论正文的候选池,一半左右的 Review 会带 body
UP_BODIES = [
    "Really clean implementation — I read through the source and the structure made sense immediately.",
    "Used this last week and it did exactly what it said. Nice work.",
    "The README alone is better than most projects I've seen. Easy to get running locally.",
    "Solid choice of stack for the problem. I'd have over-engineered this.",
    "Been looking for something like this. Starred it.",
]
DOWN_BODIES = [
    "Interesting idea, but the setup instructions didn't work for me on a clean machine.",
    "Good start — I'd want to see some tests before depending on it.",
]


class Command(BaseCommand):
    help = 'Populate the database with realistic demo data (idempotent).'

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(RNG_SEED)   # 固定种子:每次运行的"随机"结果都一样

        self._guard_superusers()

        profiles, users_created = self._seed_users()
        skills_created = self._seed_skills(profiles)
        tags, tags_created = self._seed_tags()
        projects, projects_created = self._seed_projects(rng, profiles, tags)
        reviews_created = self._seed_reviews(rng, profiles, projects)

        self._report(
            users_created, skills_created, tags_created,
            projects_created, reviews_created, projects,
        )

    # -- 安全检查 ----------------------------------------------------------
    def _guard_superusers(self):
        """绝不碰已存在的 superuser:重名就直接中止。"""
        seeded = {dev['username'] for dev in DEVELOPERS}
        clash = User.objects.filter(is_superuser=True, username__in=seeded)
        if clash.exists():
            names = ', '.join(clash.values_list('username', flat=True))
            raise CommandError(
                f"Refusing to run: superuser account(s) {names} share a username with the "
                f"seed data. Rename the seed users in {__file__} and try again."
            )

    # -- 用户 + Profile ----------------------------------------------------
    def _seed_users(self):
        """先建 User,再取 signal 自动生成的 Profile 来补字段。"""
        self.stdout.write('Creating users and profiles...')
        profiles = {}
        created_count = 0

        for dev in DEVELOPERS:
            user = User.objects.filter(username=dev['username']).first()
            if user is None:
                # create_user 触发 users.signals.createProfile,Profile 由 signal 建立
                user = User.objects.create_user(
                    username=dev['username'],
                    email=dev['email'],
                    password=PASSWORD,
                    first_name=dev['name'],
                )
                created_count += 1

            try:
                profile = user.profile          # signal 生成的那个 Profile
            except Profile.DoesNotExist:
                raise CommandError(
                    f"User '{user.username}' has no Profile. The post_save signal in "
                    f"users/signals.py did not run — check that users.apps.UsersConfig "
                    f"is in INSTALLED_APPS."
                )

            profile.name = dev['name']
            profile.email = dev['email']
            profile.location = dev['location']
            profile.short_intro = dev['short_intro']
            profile.bio = dev['bio']
            profile.social_github = dev['social_github']
            profile.social_twitter = dev['social_twitter']
            profile.social_linkedin = dev['social_linkedin']
            profile.social_youtube = dev['social_youtube']
            profile.social_website = dev['social_website']
            profile.profile_image = PROFILE_IMAGES.get(dev['username'], DEFAULT_PROFILE_IMAGE)
            profile.save()                      # 触发 updateUser signal 同步回 User

            profiles[dev['username']] = profile

        return profiles, created_count

    # -- 技能 --------------------------------------------------------------
    def _seed_skills(self, profiles):
        self.stdout.write('Creating skills...')
        created_count = 0

        for dev in DEVELOPERS:
            profile = profiles[dev['username']]
            for name, description in dev['skills']:
                skill, created = Skill.objects.get_or_create(
                    owner=profile,
                    name=name,
                    defaults={'description': description},
                )
                created_count += int(created)
                if not created and skill.description != description:
                    skill.description = description
                    skill.save()

        return created_count

    # -- 标签 --------------------------------------------------------------
    def _seed_tags(self):
        self.stdout.write('Creating tags...')
        tags = []
        created_count = 0

        for name in TAG_NAMES:
            tag, created = Tag.objects.get_or_create(name=name)
            created_count += int(created)
            tags.append(tag)

        return tags, created_count

    # -- 项目 --------------------------------------------------------------
    def _seed_projects(self, rng, profiles, tags):
        """项目只分给前 5 个主力用户,分配是打乱后的均衡分配(2-3 个/人)。"""
        self.stdout.write('Creating projects...')

        owner_pool = (PRIMARY_USERNAMES * 3)[:len(PROJECTS)]
        rng.shuffle(owner_pool)

        projects = []                            # 保持声明顺序,不用 DB 顺序(DB 按票数排序)
        created_count = 0

        for spec, owner_username in zip(PROJECTS, owner_pool):
            owner = profiles[owner_username]
            fields = {
                'owner': owner,
                'description': spec['description'],
                'demo_link': spec['demo'].format(user=owner_username),
                'source_link': f"https://github.com/{owner_username}/{spec['slug']}",
                'featured_image': PROJECT_IMAGES.get(spec['title'], DEFAULT_PROJECT_IMAGE),
            }
            project, created = Project.objects.get_or_create(
                title=spec['title'],
                defaults=fields,
            )
            created_count += int(created)

            if not created:
                for field, value in fields.items():
                    setattr(project, field, value)
                project.save()

            # .set() 而不是 .add():重复运行不会累积标签
            project.tags.set(rng.sample(tags, k=rng.randint(2, 4)))
            projects.append(project)

        return projects, created_count

    # -- 投票 --------------------------------------------------------------
    def _seed_reviews(self, rng, profiles, projects):
        """互相投票:不能自投,同一人不能重复投同一项目,正面票占多数。"""
        self.stdout.write('Creating reviews and recalculating vote counts...')
        all_profiles = list(profiles.values())
        created_count = 0

        for project in projects:
            eligible = [p for p in all_profiles if p.id != project.owner_id]   # 排除自己
            k = rng.randint(2, 5)
            voters = rng.sample(eligible, k=k)          # sample 保证同一人不重复

            # (k-1)//2 让 down 票永远严格少于一半 → up 票必定占多数
            n_down = rng.randint(0, (k - 1) // 2)
            values = ['down'] * n_down + ['up'] * (k - n_down)

            for voter, value in zip(voters, values):
                body = None
                if rng.random() < 0.5:
                    body = rng.choice(UP_BODIES if value == 'up' else DOWN_BODIES)

                # update_or_create 遵守 unique_together = [['owner', 'project']]
                _, created = Review.objects.update_or_create(
                    owner=voter,
                    project=project,
                    defaults={'value': value, 'body': body},
                )
                created_count += int(created)

            # 用 model 自己的 property 重算,和 projects/views.py、api/views.py 完全一致。
            # 它是个带副作用的 @property(内部会 save),所以不加括号。
            if project.review_set.exists():     # 防 getVoteCount 里的除零
                project.getVoteCount            # noqa: B018

        return created_count

    # -- 汇总输出 ----------------------------------------------------------
    def _report(self, users, skills, tags, projects_, reviews, projects):
        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING('Vote results'))
        for project in Project.objects.filter(id__in=[p.id for p in projects]):
            self.stdout.write(
                f"  {project.title:<24} {project.vote_total} votes, "
                f"{project.vote_ratio}% positive  (owner: {project.owner.username})"
            )

        rows = [
            ('User', users, User.objects.count()),
            ('Profile', users, Profile.objects.count()),
            ('Skill', skills, Skill.objects.count()),
            ('Project', projects_, Project.objects.count()),
            ('Tag', tags, Tag.objects.count()),
            ('Review', reviews, Review.objects.count()),
        ]

        self.stdout.write('')
        self.stdout.write(self.style.MIGRATE_HEADING(
            f"{'Model':<10} {'created':>9} {'total in DB':>13}"
        ))
        for label, created, total in rows:
            self.stdout.write(f"  {label:<10} {created:>7} {total:>13}")

        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS(
            f"Seed complete. Log in as any of: "
            f"{', '.join(d['username'] for d in DEVELOPERS)} (password: {PASSWORD})"
        ))
