--
-- PostgreSQL database dump
--

\restrict cv29NgNzbgy4E4Pr8Brjr0akAfPHgasIkXhhDo3QTfMZ9dpvmmN17GcCgLlMkAl

-- Dumped from database version 17.6
-- Dumped by pg_dump version 17.12 (Ubuntu 17.12-1.pgdg22.04+1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: postes; Type: TABLE DATA; Schema: public; Owner: postgres
--

COPY public.postes (id, nom, effectif_min, effectif_max, seuil_alerte) FROM stdin;
4	Bureau	0	\N	\N
5	Préparation	2	3	\N
7	Cuisine	1	2	\N
8	Partenariat	2	3	\N
6	Hygiène	0	2	\N
9	Salarié	4	4	\N
1	Tri Fruits & Légumes	5	8	\N
3	Chauffeur	7	9	6
2	Frais	2	3	2
\.


--
-- PostgreSQL database dump complete
--

\unrestrict cv29NgNzbgy4E4Pr8Brjr0akAfPHgasIkXhhDo3QTfMZ9dpvmmN17GcCgLlMkAl

