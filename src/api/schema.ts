/**
 * Generated from src/api/openapi.json by `npm run api:types`. Do not edit by hand.
 */

export interface paths {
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
            id: string;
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
            /** Brand */
            brand: string;
            /** Category */
            category: string;
            /** Composition */
            composition: string[];
            /** Gtin */
            gtin: string | null;
            /** Id */
            id: string;
            /** Ingredients */
            ingredients: components["schemas"]["IngredientEntry"][];
            /** Name */
            name: string;
            netQuantity: components["schemas"]["NetQuantity"];
            /** Notes */
            notes: string | null;
            nutrition: components["schemas"]["Nutrition"];
            /** Offers */
            offers: components["schemas"]["Offer"][];
            provenance: components["schemas"]["Provenance"] | null;
        };
        /** ProductPage */
        ProductPage: {
            /** Ignoredterms */
            ignoredTerms: string[];
            /** Items */
            items: components["schemas"]["Product"][];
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
                /** @description Page size; at most 100 */
                limit?: number;
                offset?: number;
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
