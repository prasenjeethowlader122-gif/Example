import random
import string

class DomainGenerator:
    """Generates 500+ domains for infrastructure rotation."""
    def __init__(self):
        self.tlds = ['.com', '.net', '.org', '.io', '.biz']
        self.keywords = ['cdn', 'api', 'static', 'secure', 'cloud', 'aws', 'edge']

    def generate(self, count=500):
        domains = []
        for _ in range(count):
            kw = random.choice(self.keywords)
            rand = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
            tld = random.choice(self.tlds)
            domains.append(f"{kw}-{rand}{tld}")
        return domains
