from setuptools import setup, find_packages

setup(
    name='draft-fpl-analysis',
    version='0.2.0',
    description='Stats and Markdown reports for a Draft Fantasy Premier League league',
    author='Mirko Jelicic',
    author_email='mirkojelicic991@gmail.com',
    packages=find_packages(),
    install_requires=[
        'requests',
        'numpy',
        'pyyaml',
    ],
    extras_require={
        'dev': ['pytest', 'httpx'],
        'live': ['fastapi', 'uvicorn', 'jinja2', 'tzdata'],
    },
    package_data={'draft_fpl_live': ['templates/*.html', 'static/*']},
    python_requires='>=3.9',
    entry_points={
        'console_scripts': [
            'dfpl=draft_fpl_analysis.main:main',
            'dfpl-live=draft_fpl_live.app:main',
        ],
    },
)
