from setuptools import setup, find_packages

setup(
    name='draft-fpl-analysis',
    version='0.1.0',
    description='',
    author='Your Name',
    author_email='your.email@example.com',
    packages=find_packages(),
    install_requires=[
        'beautifulsoup4',
        'requests',
        'pandas',
        'pathlib',
        'tabulate',
    ],
    python_requires='>=3.6',
    entry_points={
        'console_scripts': [
            'dfpl=draft_fpl_analysis.main:main',
        ],
    },
)
