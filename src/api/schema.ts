/**
 * Generated from src/api/openapi.json by `npm run api:types`. Do not edit by hand.
 */

export interface paths {
    "/api/v1/ask": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Interpret a request into filters and return the first page of matching products */
        post: operations["ask_api_v1_ask_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ask/results": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Products for an edited interpretation (no model) */
        post: operations["ask_results_api_v1_ask_results_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/ask/status": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Whether AI search is on (never calls the model) */
        get: operations["ask_status_api_v1_ask_status_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Service and database health */
        get: operations["health_api_v1_health_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/products": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Products matching include/exclude lists */
        get: operations["search_products_api_v1_products_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/products/{product_id}": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** One product with all its fields */
        get: operations["get_product_api_v1_products__product_id__get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/products/{product_id}/alternatives": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Better choices in the same category for your profile */
        get: operations["get_alternatives_api_v1_products__product_id__alternatives_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/profiles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /** Create an anonymous profile */
        post: operations["create_profile_api_v1_profiles_post"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/profiles/me": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Read your profile */
        get: operations["read_profile_api_v1_profiles_me_get"];
        /** Replace all your preferences */
        put: operations["replace_preferences_api_v1_profiles_me_put"];
        post?: never;
        /** Delete your profile and all its preferences */
        delete: operations["delete_profile_api_v1_profiles_me_delete"];
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/shelves": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Shop-by shelves with product counts */
        get: operations["get_shelves_api_v1_shelves_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/api/v1/vocabulary": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Ingredients, groups and term counts */
        get: operations["get_vocabulary_api_v1_vocabulary_get"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        /** Alternatives */
        Alternatives: {
            /** Items */
            items: components["schemas"]["Product"][];
            /** Viewedeligible */
            viewedEligible: boolean;
            /** Viewedscore */
            viewedScore: number | null;
        };
        /**
         * AskFilters
         * @description An interpretation with names already resolved to term ids. Every part maps to a browse filter or a
         *     preference field.
         */
        AskFilters: {
            /**
             * Avoid
             * @description Term ids no product may contain
             */
            avoid?: string[];
            /** Diet */
            diet?: ("vegetarian" | "eggetarian" | "vegan" | "jain") | null;
            /**
             * Feweradditives
             * @default false
             */
            fewerAdditives: boolean;
            /**
             * Include
             * @description Term ids every product must contain
             */
            include?: string[];
            /**
             * Limit
             * @description Term ids that lower the score
             */
            limit?: string[];
            /**
             * Nutrients
             * @description Nutrient thresholds by query-parameter name, e.g. protein_min
             */
            nutrients?: {
                [key: string]: number;
            };
            /**
             * Prefer
             * @description Term ids that raise the score
             */
            prefer?: string[];
            /** Shelf */
            shelf?: string | null;
        };
        /** AskRequest */
        AskRequest: {
            /**
             * Query
             * @description The request in plain language
             */
            query: string;
        };
        /** AskResponse */
        AskResponse: {
            interpretation: components["schemas"]["AskFilters"];
            /** Notunderstood */
            notUnderstood: string[];
            /** Recommended */
            recommended: boolean;
            results: components["schemas"]["ProductPage"];
            /** Savedpreferencesapplied */
            savedPreferencesApplied: boolean;
        };
        /** AskResults */
        AskResults: {
            /** Recommended */
            recommended: boolean;
            results: components["schemas"]["ProductPage"];
            /** Savedpreferencesapplied */
            savedPreferencesApplied: boolean;
        };
        /** AskResultsRequest */
        AskResultsRequest: {
            interpretation: components["schemas"]["AskFilters"];
            /**
             * Limit
             * @default 20
             */
            limit: number;
            /**
             * Offset
             * @default 0
             */
            offset: number;
        };
        /** AskStatus */
        AskStatus: {
            /** Enabled */
            enabled: boolean;
            /** Model */
            model: string | null;
        };
        /** BrokenRule */
        BrokenRule: {
            /**
             * Kind
             * @enum {string}
             */
            kind: "label" | "diet" | "avoid-ingredient" | "avoid-text" | "avoid-allergen" | "avoid-trace";
            /** Termid */
            termId?: string | null;
            /** Text */
            text: string;
        };
        /** CreatedProfile */
        CreatedProfile: {
            /**
             * Id
             * Format: uuid
             */
            id: string;
            preferences: components["schemas"]["Preferences"];
            /** Token */
            token: string;
        };
        /** Diets */
        Diets: {
            /**
             * Eggetarian
             * @enum {string}
             */
            eggetarian: "yes" | "no" | "unknown";
            /**
             * Jain
             * @enum {string}
             */
            jain: "yes" | "no" | "unknown";
            /**
             * Vegan
             * @enum {string}
             */
            vegan: "yes" | "no" | "unknown";
            /**
             * Vegetarian
             * @enum {string}
             */
            vegetarian: "yes" | "no" | "unknown";
        };
        /**
         * Fit
         * @description How the product fits the profile's hard rules (only with a profile that has preferences).
         */
        Fit: {
            /** Brokenrules */
            brokenRules: components["schemas"]["BrokenRule"][];
            /** Eligible */
            eligible: boolean;
        };
        /** HTTPValidationError */
        HTTPValidationError: {
            /** Detail */
            detail?: components["schemas"]["ValidationError"][];
        };
        /** IngredientEntry */
        IngredientEntry: {
            /** Contains */
            contains: components["schemas"]["IngredientEntry"][];
            /** Id */
            id: string | null;
            /** Text */
            text: string;
        };
        /** NetQuantity */
        NetQuantity: {
            /**
             * Unit
             * @enum {string}
             */
            unit: "g" | "ml" | "pieces";
            /** Value */
            value: number;
        };
        /**
         * Nutrition
         * @description Per 100 g or 100 ml. null means unknown, never 0.
         */
        Nutrition: {
            /** Addedsugarsg */
            addedSugarsG: number | null;
            /**
             * Basis
             * @enum {string}
             */
            basis: "100g" | "100ml";
            /** Carbsg */
            carbsG: number | null;
            /** Cholesterolmg */
            cholesterolMg: number | null;
            /** Energykcal */
            energyKcal: number | null;
            /** Fatg */
            fatG: number | null;
            /** Fibreg */
            fibreG: number | null;
            /** Proteing */
            proteinG: number | null;
            /** Satfatg */
            satFatG: number | null;
            /** Sodiummg */
            sodiumMg: number | null;
            /** Totalsugarsg */
            totalSugarsG: number | null;
            /** Transfatg */
            transFatG: number | null;
        };
        /** Offer */
        Offer: {
            /** Available */
            available: boolean | null;
            /** Mrpinr */
            mrpInr: number | null;
            /** Priceinr */
            priceInr: number;
            /** Source */
            source: string;
            /** Updatedat */
            updatedAt: string | null;
            /** Url */
            url: string | null;
        };
        /** Preferences */
        Preferences: {
            /**
             * Avoid
             * @description Term ids to avoid strictly, e.g. allergens
             */
            avoid?: string[];
            /** Diet */
            diet?: ("none" | "vegetarian" | "eggetarian" | "vegan" | "jain") | null;
            /**
             * Limit
             * @description Term ids to have less of
             */
            limit?: string[];
            /** Nutritiongoals */
            nutritionGoals?: ("low-sugar" | "low-sodium" | "low-sat-fat" | "high-protein" | "high-fibre")[];
            /**
             * Prefer
             * @description Term ids to have more of
             */
            prefer?: string[];
        };
        /** Product */
        Product: {
            /** Allergens */
            allergens: string[];
            /** Brand */
            brand: string;
            /** Category */
            category: string;
            /** Composition */
            composition: string[];
            /**
             * Dietmarks
             * @default []
             */
            dietMarks: string[];
            diets: components["schemas"]["Diets"];
            fit?: components["schemas"]["Fit"] | null;
            /** Gtin */
            gtin: string | null;
            /** Id */
            id: string;
            /** Ingredients */
            ingredients: components["schemas"]["IngredientEntry"][];
            /**
             * Labelstatus
             * @enum {string}
             */
            labelStatus: "complete" | "partial" | "missing";
            /** Name */
            name: string;
            netQuantity: components["schemas"]["NetQuantity"] | null;
            /** Notes */
            notes: string | null;
            /** Novagroup */
            novaGroup: number | null;
            nutrition: components["schemas"]["Nutrition"];
            /** Nutritioncomplete */
            nutritionComplete: boolean;
            /** Offers */
            offers: components["schemas"]["Offer"][];
            provenance: components["schemas"]["Provenance"] | null;
            recommendation?: components["schemas"]["Recommendation"] | null;
            /**
             * Shelves
             * @default []
             */
            shelves: string[];
            /** Traces */
            traces: string[];
        };
        /** ProductPage */
        ProductPage: {
            /** Ignoredshelf */
            ignoredShelf?: string | null;
            /** Ignoredterms */
            ignoredTerms: string[];
            /** Items */
            items: components["schemas"]["Product"][];
            /** Leftout */
            leftOut?: number | null;
            /** Leftoutnutrition */
            leftOutNutrition?: number | null;
            /** Limit */
            limit: number;
            /** Nextoffset */
            nextOffset: number | null;
            /** Offset */
            offset: number;
            /** Total */
            total: number;
        };
        /** ProfileResponse */
        ProfileResponse: {
            /**
             * Createdat
             * Format: date-time
             */
            createdAt: string;
            /**
             * Id
             * Format: uuid
             */
            id: string;
            preferences: components["schemas"]["Preferences"];
            /**
             * Updatedat
             * Format: date-time
             */
            updatedAt: string;
        };
        /** Provenance */
        Provenance: {
            /** Fetchedat */
            fetchedAt: string;
            /** Source */
            source: string;
            /** Url */
            url: string;
        };
        /**
         * Reason
         * @description One reason a product was recommended or suggested; `text` is ready to show, the rest is for checking.
         */
        Reason: {
            /** Basis */
            basis?: ("100g" | "100ml") | null;
            /** Goal */
            goal?: string | null;
            /**
             * Kind
             * @enum {string}
             */
            kind: "diet" | "avoid" | "prefer" | "limit" | "goal-met" | "goal-missed";
            /** Othervalue */
            otherValue?: number | null;
            /** Termid */
            termId?: string | null;
            /** Text */
            text: string;
            /** Unit */
            unit?: string | null;
            /** Value */
            value?: number | null;
        };
        /** Recommendation */
        Recommendation: {
            /** Reasons */
            reasons: components["schemas"]["Reason"][];
            /** Score */
            score: number;
        };
        /** ShelfInfo */
        ShelfInfo: {
            /** Complete */
            complete: number;
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Products */
            products: number;
        };
        /** ShelvesResponse */
        ShelvesResponse: {
            /** Shelves */
            shelves: components["schemas"]["ShelfInfo"][];
        };
        /** ValidationError */
        ValidationError: {
            /** Context */
            ctx?: Record<string, never>;
            /** Input */
            input?: unknown;
            /** Location */
            loc: (string | number)[];
            /** Message */
            msg: string;
            /** Error Type */
            type: string;
        };
        /** VocabularyGroup */
        VocabularyGroup: {
            /** Id */
            id: string;
            /** Members */
            members: string[];
            /** Name */
            name: string;
            /** Rationale */
            rationale: string | null;
            /** Synonyms */
            synonyms: string[];
        };
        /** VocabularyIngredient */
        VocabularyIngredient: {
            /**
             * Countsas
             * @default []
             */
            countsAs: string[];
            /** Id */
            id: string;
            /** Name */
            name: string;
            /** Synonyms */
            synonyms: string[];
        };
        /** VocabularyResponse */
        VocabularyResponse: {
            /** Counts */
            counts: {
                [key: string]: number;
            };
            /** Groups */
            groups: components["schemas"]["VocabularyGroup"][];
            /** Ingredients */
            ingredients: components["schemas"]["VocabularyIngredient"][];
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    ask_api_v1_ask_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AskResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
            /** @description AI search is off, or the model did not answer */
            503: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    ask_results_api_v1_ask_results_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["AskResultsRequest"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AskResults"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    ask_status_api_v1_ask_status_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["AskStatus"];
                };
            };
        };
    };
    health_api_v1_health_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": unknown;
                };
            };
        };
    };
    search_products_api_v1_products_get: {
        parameters: {
            query?: {
                /** @description Comma-separated term ids; all must be contained */
                in?: string | null;
                /** @description Comma-separated term ids; none may be contained */
                ex?: string | null;
                /** @description Only products whose label status is complete (every ingredient recognised) */
                complete?: boolean;
                /** @description Page size; at most 100 */
                limit?: number;
                offset?: number;
                /** @description recommended: only products eligible for your profile, by score (needs a profile token) */
                order?: "name" | "recommended";
                /** @description A shelf id (GET /shelves); unknown ids are ignored and reported */
                shelf?: string | null;
                /** @description Protein at least this, g per 100 g/ml */
                protein_min?: number | null;
                /** @description Fibre at least this, g per 100 g/ml */
                fibre_min?: number | null;
                /** @description Total sugars at most this, g per 100 g/ml */
                sugar_max?: number | null;
                /** @description Added sugars at most this, g per 100 g/ml */
                added_sugar_max?: number | null;
                /** @description Sodium at most this, mg per 100 g/ml */
                sodium_max?: number | null;
                /** @description Saturated fat at most this, g per 100 g/ml */
                satfat_max?: number | null;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProductPage"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_product_api_v1_products__product_id__get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Product"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    get_alternatives_api_v1_products__product_id__alternatives_get: {
        parameters: {
            query?: never;
            header?: never;
            path: {
                product_id: string;
            };
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["Alternatives"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    create_profile_api_v1_profiles_post: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            201: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["CreatedProfile"];
                };
            };
        };
    };
    read_profile_api_v1_profiles_me_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProfileResponse"];
                };
            };
        };
    };
    replace_preferences_api_v1_profiles_me_put: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["Preferences"];
            };
        };
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ProfileResponse"];
                };
            };
            /** @description Validation Error */
            422: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["HTTPValidationError"];
                };
            };
        };
    };
    delete_profile_api_v1_profiles_me_delete: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            204: {
                headers: {
                    [name: string]: unknown;
                };
                content?: never;
            };
        };
    };
    get_shelves_api_v1_shelves_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ShelvesResponse"];
                };
            };
        };
    };
    get_vocabulary_api_v1_vocabulary_get: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Successful Response */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["VocabularyResponse"];
                };
            };
        };
    };
}
