import re
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

COMMON_SKILLS = {
    "python", "java", "c++", "javascript", "typescript", "sql", "postgresql",
    "mongodb", "fastapi", "flask", "django", "react", "node.js", "docker",
    "kubernetes", "aws", "azure", "gcp", "git", "machine learning", "nlp",
    "deep learning", "pytorch", "tensorflow", "scikit-learn", "pandas", "numpy",
    "power bi", "tableau", "excel", "rest api", "linux", "html", "css"
}


class ResumeMatcher:
    @staticmethod
    def extract_skills(text: str) -> set[str]:
        found = set()
        for skill in COMMON_SKILLS:
            pattern = r"\b" + re.escape(skill) + r"\b"
            if re.search(pattern, text):
                found.add(skill)
        return found

    def score_candidate(self, jd_text: str, resume_text: str) -> dict:
        vec_phrase = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
        tfidf_phrase = vec_phrase.fit_transform([jd_text, resume_text])
        context_score = float(cosine_similarity(tfidf_phrase[0:1], tfidf_phrase[1:2])[0][0])

        vec_word = TfidfVectorizer(stop_words="english")
        tfidf_word = vec_word.fit_transform([jd_text, resume_text])
        keyword_score = float(cosine_similarity(tfidf_word[0:1], tfidf_word[1:2])[0][0])

        jd_skills = self.extract_skills(jd_text)
        res_skills = self.extract_skills(resume_text)
        matched = sorted(jd_skills & res_skills)
        missing = sorted(jd_skills - res_skills)

        skill_ratio = (len(matched) / len(jd_skills)) if jd_skills else context_score
        final_score = round((0.4 * context_score + 0.2 * keyword_score + 0.4 * skill_ratio) * 100, 2)

        return {
            "final_score": min(final_score, 100.0),
            "semantic_score": round(context_score * 100, 2),
            "keyword_score": round(keyword_score * 100, 2),
            "matched_skills": matched,
            "missing_skills": missing,
        }
